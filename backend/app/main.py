from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes.ai import router as ai_router
from app.routes.clients import router as clients_router
from app.routes.eye_shape_guides import router as eye_shape_guides_router
from app.routes.health import router as health_router
from app.routes.knowledge import router as knowledge_router
from app.routes.lashmaps import router as lashmaps_router
from app.routes.templates import router as templates_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(ai_router)
    app.include_router(clients_router)
    app.include_router(eye_shape_guides_router)
    app.include_router(health_router)
    app.include_router(knowledge_router)
    app.include_router(lashmaps_router)
    app.include_router(templates_router)
    return app


app = create_app()
