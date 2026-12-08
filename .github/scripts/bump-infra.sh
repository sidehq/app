#!/usr/bin/env bash
# Pins the digest of each built service in sidehq/infra with a single commit.
set -euo pipefail
shopt -s nullglob

: "${DIGESTS_DIR:?}" "${INFRA_DIR:?}" "${APP_SHA:?}" "${APP_REPO:?}" "${KUSTOMIZE_IMAGE:?}"

kz() {
  local dir=$1
  shift
  docker run --rm --user "$(id -u):$(id -g)" -v "$INFRA_DIR:/w" -w "/w/$dir" "$KUSTOMIZE_IMAGE" "$@"
}

# An older run (a re-run, or a slower build) must not roll back a newer digest.
pinned_is_newer() {
  local pinned
  pinned=$(git -C "$INFRA_DIR" log -1 --format='%(trailers:key=App-Commit,valueonly)' -- "$1")
  [[ -n $pinned ]] && [[ $(gh api "repos/$APP_REPO/compare/$pinned...$APP_SHA" --jq .status) == behind ]]
}

pin_all() {
  bumped=()
  for digest_file in "$DIGESTS_DIR"/*; do
    local service ms
    service=$(basename "$digest_file")
    ms=${service%-service}
    if pinned_is_newer "services/$ms/image/kustomization.yaml"; then
      echo "skip $ms: infra already pins a newer app commit"
      continue
    fi
    kz "services/$ms/image" edit set image "override-me=ghcr.io/sidehq/$service@$(<"$digest_file")"
    git -C "$INFRA_DIR" diff --quiet -- "services/$ms" && continue
    kz "services/$ms" build . >/dev/null
    bumped+=("$ms")
  done
}

# Concurrent runs: on a rejected push, start over from the new main.
for attempt in 1 2 3 4 5; do
  git -C "$INFRA_DIR" fetch -q origin main
  git -C "$INFRA_DIR" reset -q --hard origin/main
  pin_all
  if ((${#bumped[@]} == 0)); then
    echo "nothing to pin"
    exit 0
  fi
  git -C "$INFRA_DIR" commit -q -a \
    -m "bump(services): ${bumped[*]} a app@${APP_SHA:0:7}" \
    -m "App-Commit: $APP_SHA"
  if git -C "$INFRA_DIR" push -q origin HEAD:main; then
    exit 0
  fi
  sleep $((attempt * 5))
done

echo "push to sidehq/infra rejected after $attempt attempts" >&2
exit 1
