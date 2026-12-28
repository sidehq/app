import logging
import re
import time
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from backend_common.logging.context import request_id_ctx, user_id_ctx
from backend_common.logging.logger import get_logger

logger = get_logger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"
# The header comes from the internet; anything else gets a fresh id.
VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")
# Kubelet probes hit it every few seconds and would bury real traffic.
UNLOGGED_PATHS = frozenset({"/v1/health"})


def add_request_logging(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next) -> Response:
        request_id = _request_id_from(request)
        request_token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("unhandled_error", extra={"method": request.method, "path": request.url.path})
                response = JSONResponse(
                    status_code=500,
                    content={"message": "Internal server error", "code": "INTERNAL_ERROR"},
                )

            response.headers[REQUEST_ID_HEADER] = request_id
            if request.url.path not in UNLOGGED_PATHS:
                _log_request(request, response.status_code, time.perf_counter() - started)
            return response
        finally:
            request_id_ctx.reset(request_token)


def _request_id_from(request: Request) -> str:
    received = request.headers.get(REQUEST_ID_HEADER, "")
    return received if VALID_REQUEST_ID.fullmatch(received) else str(uuid.uuid4())


def _log_request(request: Request, status_code: int, elapsed_s: float) -> None:
    # The endpoint runs in a child task, so the user_id it sets never reaches this context.
    principal = getattr(request.state, "principal", None)
    user_token = user_id_ctx.set(str(principal.sub) if principal else None)
    route = request.scope.get("route")
    try:
        logger.log(
            _level_for(status_code),
            "request_completed",
            extra={
                "method": request.method,
                "route": getattr(route, "path", None),
                "path": request.url.path,
                "status": status_code,
                "duration_ms": round(elapsed_s * 1000, 1),
            },
        )
    finally:
        user_id_ctx.reset(user_token)


def _level_for(status_code: int) -> int:
    if status_code >= 500:
        return logging.ERROR
    if status_code >= 400:
        return logging.WARNING
    return logging.INFO
