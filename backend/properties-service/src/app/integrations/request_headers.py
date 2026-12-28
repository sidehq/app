from backend_common.logging.context import request_id_ctx


def request_id_headers() -> dict[str, str]:
    """Forwards the caller's request id so the downstream service logs under the same one."""
    request_id = request_id_ctx.get()
    return {"X-Request-ID": request_id} if request_id else {}
