import { useRoute, useRouter } from "vue-router";

// "//host" y "/\host" los navegadores los leen como otro dominio
const INTERNAL_PATH = /^\/(?![/\\])/;

export function usePostAuthRedirect() {
  const route = useRoute();
  const router = useRouter();

  function redirectAfterAuth() {
    const { redirect } = route.query;
    const isKnownPath =
      typeof redirect === "string" &&
      INTERNAL_PATH.test(redirect) &&
      router.resolve(redirect).matched.length > 0;

    return router.push(isKnownPath ? redirect : { name: "home" });
  }

  return { redirectAfterAuth };
}
