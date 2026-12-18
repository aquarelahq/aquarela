import argparse
import threading
import webbrowser
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse, PlainTextResponse
from starlette.exceptions import HTTPException

from aquarela import annotations, classes, errors, images, projects
from aquarela.db import database_url, make_engine, migrate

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
app.include_router(projects.router)
app.include_router(classes.router)
app.include_router(images.router)
app.include_router(annotations.router)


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


def open_folder(folder: Path) -> None:
    url = database_url()
    migrate(url)
    engine = make_engine(url)
    with engine.begin() as conn:
        projects.open_folder(conn, folder.resolve())
    engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="aquarela", description="Serve Aquarela on this machine."
    )
    parser.add_argument("folder", nargs="?", type=Path, help="folder of images")
    parser.add_argument("--port", type=int, default=8080, help="default 8080")
    parser.add_argument("--no-browser", action="store_true", help="do not open it")
    args = parser.parse_args(argv)
    if args.folder is not None:
        if not args.folder.is_dir():
            parser.error(f"{args.folder} is not a folder")
        open_folder(args.folder)
    if not args.no_browser:
        url = f"http://127.0.0.1:{args.port}"
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
