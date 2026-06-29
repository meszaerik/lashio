from fastapi import FastAPI

from app.config import get_settings
from app.routes.health import router as health_router
from app.routes.knowledge import router as knowledge_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.include_router(health_router)
    app.include_router(knowledge_router)
    return app


app = create_app()
