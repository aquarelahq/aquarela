from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body
from pydantic import BaseModel, ConfigDict, Field, Strict, TypeAdapter, ValidationError

from aquarela.api.deps import Conn, Uow
from aquarela.db.repositories.annotations import AnnotationRepository
from aquarela.db.repositories.classes import ClassRepository
from aquarela.errors import ApiError
from aquarela.services import images

router = APIRouter(prefix="/api/images/{iid}/annotations")

Num = Annotated[float, Strict()]


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Strict(), Field(min_length=1)]
    class_id: Annotated[str, Strict()]


class Box(Shape):
    type: Literal["box"]
    x: Num
    y: Num
    w: Num = Field(gt=0)
    h: Num = Field(gt=0)


class Polygon(Shape):
    type: Literal["polygon"]
    points: list[tuple[Num, Num]] = Field(min_length=3)


class Point(Shape):
    type: Literal["point"]
    x: Num
    y: Num


class AnnotationsIn(BaseModel):
    version: Annotated[int, Strict()]
    shapes: list[Annotated[Box | Polygon | Point, Field(discriminator="type")]]


def _invalid(message: str) -> ApiError:
    return ApiError(422, "invalid_request", message)


def _parse(data: Any) -> AnnotationsIn:
    try:
        return TypeAdapter(AnnotationsIn).validate_python(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise _invalid(f"{where}: {first['msg']}".strip(": ")) from exc


def _corners(s: Box | Polygon | Point) -> list[tuple[float, float]]:
    if isinstance(s, Box):
        return [(s.x, s.y), (s.x + s.w, s.y + s.h)]
    if isinstance(s, Polygon):
        return s.points
    return [(s.x, s.y)]


@router.get("")
def get_annotations(iid: str, conn: Conn, uow: Uow) -> dict:
    images.get_image(uow, iid)
    return AnnotationRepository(conn).get(iid)


@router.put("")
def put_annotations(
    iid: str, conn: Conn, uow: Uow, data: Annotated[Any, Body()] = None
) -> dict:
    image = images.get_image(uow, iid)
    body = _parse(data)
    classes = {c["id"] for c in ClassRepository(conn, image.project_id).list()}
    ids = [s.id for s in body.shapes]
    if len(set(ids)) != len(ids):
        raise _invalid("shapes: ids must be unique")
    for s in body.shapes:
        if s.class_id not in classes:
            raise _invalid(f"shapes: unknown class_id {s.class_id}")
        if any(
            not (0 <= x <= image.width and 0 <= y <= image.height)
            for x, y in _corners(s)
        ):
            raise _invalid(f"shapes: shape {s.id} is outside the image")
    return AnnotationRepository(conn).save(iid, body.version, data["shapes"])
