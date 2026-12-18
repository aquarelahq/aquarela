from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from aquarela.api.deps import Uow
from aquarela.domain.model import Image, Status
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


@router.get("/projects/{pid}/images")
def list_images(
    pid: str,
    uow: Uow,
    status: Status | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> dict:
    page = images.list_images(uow, pid, status, cursor, limit)
    return {"items": [image_out(i) for i in page.items], "next": page.next}


@router.get("/images/{iid}/file")
def image_file(iid: str, uow: Uow) -> FileResponse:
    return FileResponse(images.image_file(uow, iid))


@router.patch("/images/{iid}")
def change_status(iid: str, data: StatusIn, uow: Uow) -> dict:
    return image_out(images.change_status(uow, iid, data.status))
