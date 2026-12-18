import argparse
import threading
import webbrowser
from pathlib import Path

import uvicorn

from aquarela.app import app
from aquarela.db.engine import database_url, make_engine, migrate
from aquarela.db.sql.uow import SqlUnitOfWork
from aquarela.services import projects


def open_folder(folder: Path) -> str:
    url = database_url()
    migrate(url)
    engine = make_engine(url)
    try:
        return projects.open_folder(SqlUnitOfWork(engine), folder.resolve()).id
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="aquarela", description="Serve Aquarela on this machine."
    )
    parser.add_argument("folder", nargs="?", type=Path, help="folder of images")
    parser.add_argument("--port", type=int, default=8080, help="default 8080")
    parser.add_argument("--no-browser", action="store_true", help="do not open it")
    args = parser.parse_args(argv)
    url = f"http://127.0.0.1:{args.port}"
    if args.folder is not None:
        if not args.folder.is_dir():
            parser.error(f"{args.folder} is not a folder")
        url += f"/projects/{open_folder(args.folder)}"
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
