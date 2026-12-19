from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse, PlainTextResponse
from starlette.exceptions import HTTPException

from aquarela import errors
from aquarela.api import annotations, classes, folders, images, projects
from aquarela.db.engine import database_url, make_engine, migrate
from aquarela.hosts import AllowedHosts

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    url = database_url()
    migrate(url)
    app.state.engine = make_engine(url)
    yield
    app.state.engine.dispose()


app = FastAPI(title="Aquarela", lifespan=lifespan)
errors.install(app)
app.add_middleware(AllowedHosts)
app.include_router(projects.router)
app.include_router(classes.router)
app.include_router(images.router)
app.include_router(annotations.router)
app.include_router(folders.router)


@app.get("/api/health", response_class=PlainTextResponse)
def health() -> str:
    return "ok"


@app.exception_handler(HTTPException)
async def web_app(request: Request, exc: HTTPException) -> Response:
    """Serve the built web app for GET paths outside `/api` that match no route."""
    path = request.url.path
    index = STATIC / "index.html"
    if exc.status_code != 404 or request.method not in ("GET", "HEAD"):
        return await http_exception_handler(request, exc)
    if path == "/api" or path.startswith("/api/") or not index.is_file():
        return await http_exception_handler(request, exc)
    file = (STATIC / path.lstrip("/")).resolve()
    if file.is_file() and file.is_relative_to(STATIC.resolve()):
        return FileResponse(file)
    return FileResponse(index)
