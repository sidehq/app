from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.handlers.exception_handlers import register_exception_handlers
from app.api.main import api_router
from app.core.config.settings import settings
from backend_common.logging.logger import setup_logging
from backend_common.middleware.request_logging import (
    REQUEST_ID_HEADER,
    add_request_logging,
)


def create_app() -> FastAPI:
    setup_logging(service="catalog-service")

    app = FastAPI(
        title="Catalog ms",
        version="0.1.0",
        generate_unique_id_function=lambda route: route.name,
    )

    add_request_logging(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )

    register_exception_handlers(app)

    app.include_router(api_router, prefix="/v1")

    return app


app = create_app()
