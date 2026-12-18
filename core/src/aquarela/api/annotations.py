from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body
from pydantic import BaseModel, ConfigDict, Field, Strict, TypeAdapter, ValidationError

from aquarela.api.deps import Uow
from aquarela.domain.errors import InvalidInput
from aquarela.services import annotations, images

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


def _parse(data: Any) -> AnnotationsIn:
    try:
        return TypeAdapter(AnnotationsIn).validate_python(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise InvalidInput(f"{where}: {first['msg']}".strip(": ")) from exc


@router.get("")
def get_annotations(iid: str, uow: Uow) -> dict:
    saved = annotations.get_annotations(uow, iid)
    return {"version": saved.version, "shapes": saved.shapes}


@router.put("")
def put_annotations(iid: str, uow: Uow, data: Annotated[Any, Body()] = None) -> dict:
    images.get_image(uow, iid)
    body = _parse(data)
    saved = annotations.save_annotations(uow, iid, body.version, data["shapes"])
    return {"version": saved.version}
