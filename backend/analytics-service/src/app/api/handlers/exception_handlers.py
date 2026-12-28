import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend_common.exceptions.base import BaseError
from backend_common.logging.logger import get_logger

logger = get_logger(__name__)


ERROR_CODE_TO_HTTP_STATUS: dict[str, int] = {
    # prediction
    "PREDICTION_PERSISTENCE_ERROR": 500,
    # auth
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(BaseError)
    async def base_error_handler(request: Request, exc: BaseError):
        logger.log(
            logging.ERROR if exc.http_status >= 500 else logging.WARNING,
            "business_error",
            extra={
                "error_code": exc.code,
                "http_status": exc.http_status,
                "path": request.url.path,
            },
            exc_info=exc if exc.http_status >= 500 else None,
        )
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "message": exc.message,
                "code": exc.code,
                "context": exc.context,
            },
        )
