from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from aquarela.api.deps import Conn
from aquarela.db.repositories.images import ImageRepository
from aquarela.db.repositories.projects import ProjectRepository
from aquarela.errors import ApiError

router = APIRouter(prefix="/api")

Status = Literal["todo", "in_progress", "in_review", "done"]


class StatusIn(BaseModel):
    status: Status


@router.get("/projects/{pid}/images")
def list_images(
    pid: str,
    conn: Conn,
    status: Status | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> dict:
    ProjectRepository(conn).get(pid)
    return ImageRepository(conn).page(pid, status, cursor, limit)


@router.get("/images/{iid}/file")
def image_file(iid: str, conn: Conn) -> FileResponse:
    row = ImageRepository(conn).get(iid)
    root = Path(row.root_path)
    path = (root / row.rel_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ApiError(404, "not_found", "The file is missing on disk.")
    return FileResponse(path)


@router.patch("/images/{iid}")
def change_status(iid: str, data: StatusIn, conn: Conn) -> dict:
    return ImageRepository(conn).set_status(iid, data.status)
