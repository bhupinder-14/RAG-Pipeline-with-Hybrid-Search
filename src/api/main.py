from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from src.api import routes_health, routes_ingest, routes_query
from src.api.dependencies import Services, build_services
from src.config import Settings, get_settings
from src.generation.pipeline import GenerationUnavailable
from src.ingestion.pipeline import IndexUnavailable


def create_app(
    settings: Settings | None = None, factory: Callable[[Settings], Services] = build_services
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.services = factory(settings or get_settings())
        try:
            yield
        finally:
            app.state.services.close()

    api = FastAPI(title="NovaCloud Knowledge Assistant", version="0.2.0", lifespan=lifespan)
    for module in (routes_health, routes_ingest, routes_query):
        api.include_router(module.router)

    @api.get("/", include_in_schema=False)
    def home():
        return FileResponse(Path(__file__).with_name("index.html"))

    @api.exception_handler(IndexUnavailable)
    async def index_error(_request: Request, exc: IndexUnavailable):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    @api.exception_handler(GenerationUnavailable)
    async def provider_error(_request: Request, exc: GenerationUnavailable):
        return JSONResponse({"detail": str(exc)}, status_code=502)

    return api


app = create_app()
