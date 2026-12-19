import io
import re
from dataclasses import dataclass

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from starlette.datastructures import FormData, UploadFile
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException

from aquarela.api.deps import Uow
from aquarela.domain.errors import InvalidInput
from aquarela.domain.model import STATUSES, Image, Status
from aquarela.services import images

router = APIRouter(prefix="/api")


class StatusIn(BaseModel):
    status: Status


def image_out(i: Image) -> dict:
    return {
        "id": i.id,
        "name": i.name,
        "width": i.width,
        "height": i.height,
        "status": i.status,
    }


MAX_LIMIT = 1000
DEFAULT_LIMIT = 100
THUMBNAIL_CACHE = "private, max-age=31536000, immutable"


@dataclass(frozen=True)
class PageQuery:
    status: str | None
    cursor: str | None
    limit: int
    with_shapes: bool


def _one(request: Request, name: str) -> str | None:
    values = request.query_params.getlist(name)
    if len(values) > 1:
        raise InvalidInput(f"{name}: give it once")
    return values[0] if values else None


def _page_query(request: Request) -> PageQuery:
    """The list's parameters, checked after the project so `404` comes first."""
    status = _one(request, "status")
    if status is not None and status not in STATUSES:
        raise InvalidInput(f"status: must be one of {', '.join(STATUSES)}")
    limit = _one(request, "limit")
    if limit is not None and not (limit.isdigit() and 1 <= int(limit) <= MAX_LIMIT):
        raise InvalidInput(f"limit: must be a whole number from 1 to {MAX_LIMIT}")
    include = request.query_params.getlist("include")
    if include not in ([], ["shapes"]):
        raise InvalidInput("include: the only value is shapes, given once")
    return PageQuery(
        status, _one(request, "cursor"), int(limit or DEFAULT_LIMIT), bool(include)
    )


@router.get("/projects/{pid}/images")
def list_images(pid: str, request: Request, uow: Uow) -> dict:
    images.project_folder(uow, pid)
    q = _page_query(request)
    if not q.with_shapes:
        page = images.list_images(uow, pid, q.status, q.cursor, q.limit)
        return {"items": [image_out(i) for i in page.items], "next": page.next}
    page, shapes = images.list_images_with_shapes(uow, pid, q.status, q.cursor, q.limit)
    return {
        "items": [image_out(i) | {"shapes": shapes.get(i.id, [])} for i in page.items],
        "next": page.next,
    }


@router.get("/images/{iid}/thumbnail")
def image_thumbnail(iid: str, uow: Uow) -> Response:
    return Response(
        images.thumbnail(uow, iid),
        media_type="image/jpeg",
        headers={"Cache-Control": THUMBNAIL_CACHE},
    )


@router.get("/images/{iid}/file")
def image_file(iid: str, uow: Uow) -> FileResponse:
    return FileResponse(images.image_file(uow, iid))


@router.patch("/images/{iid}")
def change_status(iid: str, data: StatusIn, uow: Uow) -> dict:
    return image_out(images.change_status(uow, iid, data.status))


# Browsers send `"` and control characters of a file name as `%22`, `%0D`…
_ESCAPED = re.compile(r"%(2[2]|[01][0-9A-Fa-f]|7[Ff])")


def _sent_name(part: UploadFile | str) -> str:
    if isinstance(part, str):  # a part with an empty file name arrives as text
        return ""
    return _ESCAPED.sub(lambda m: chr(int(m.group(1), 16)), part.filename or "")


async def _read_form(request: Request, max_files: int) -> FormData:
    """The multipart body, with only `files` parts and at most `max_files`."""
    content_type = request.headers.get("content-type", "")
    if not content_type.lower().startswith("multipart/form-data"):
        raise InvalidInput("The body must be multipart/form-data.")
    try:
        form = await request.form(max_files=max_files, max_fields=max_files)
    except (MultiPartException, HTTPException):  # too many parts, or malformed
        raise InvalidInput(
            f"The body must be multipart with at most {max_files} files."
        ) from None
    keys = [key for key, _ in form.multi_items()]
    if not keys or any(key != "files" for key in keys):
        await form.close()
        raise InvalidInput("The body must have only parts named files.")
    return form


def _sent_file(part: UploadFile | str) -> images.SentFile:
    if isinstance(part, str):
        data = part.encode()
        return images.SentFile("", len(data), io.BytesIO(data))
    return images.SentFile(_sent_name(part), part.size or 0, part.file)


@router.post("/projects/{pid}/images")
async def add_images(pid: str, request: Request, uow: Uow) -> dict:
    folder = await run_in_threadpool(images.project_folder, uow, pid)
    limits = request.app.state.upload_limits
    form = await _read_form(request, limits.files)
    try:
        files = [_sent_file(part) for _, part in form.multi_items()]
        result = await run_in_threadpool(
            images.add_images, uow, pid, folder, files, limits.bytes
        )
    finally:
        await form.close()
    return {
        "added": [image_out(i) for i in result.added],
        "failed": [
            {"file": f.file, "error": {"code": f.code, "message": f.message}}
            for f in result.failed
        ],
    }
