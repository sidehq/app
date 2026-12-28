from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.handlers.exception_handlers import register_exception_handlers
from app.api.main import api_router
from app.core.config.settings import settings
from app.core.scheduler import lifespan
from backend_common.logging.logger import setup_logging
from backend_common.middleware.request_logging import (
    REQUEST_ID_HEADER,
    add_request_logging,
)


def create_app() -> FastAPI:
    setup_logging(service="users-service")

    app = FastAPI(
        title="Mi casa en minutos",
        lifespan=lifespan
    )

    add_request_logging(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )

    register_exception_handlers(app)

    app.include_router(api_router, prefix="/v1")
    return app

app = create_app()
