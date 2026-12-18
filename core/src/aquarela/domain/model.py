"""Domain entities: plain dataclasses with no framework or storage details."""

from dataclasses import dataclass, field
from typing import Literal, get_args

Status = Literal["todo", "in_progress", "in_review", "done"]
STATUSES: tuple[str, ...] = get_args(Status)


@dataclass
class Project:
    """A folder of images to label."""

    id: str
    name: str
    path: str
    created_at: int
    updated_at: int


@dataclass
class LabelClass:
    """A label class of a project, in the order of the side panel."""

    id: str
    project_id: str
    name: str
    color: str
    key: str | None
    position: int


@dataclass
class Image:
    """An image file at the root of its project folder."""

    id: str
    project_id: str
    name: str
    width: int
    height: int
    status: str
    created_at: int
    updated_at: int


@dataclass
class ImagePage:
    """One page of images and the cursor of the next one, if any."""

    items: list[Image]
    next: str | None


@dataclass
class Annotations:
    """The shapes of one image. Version 0 means nothing was saved yet."""

    image_id: str
    version: int = 0
    shapes: list[dict] = field(default_factory=list)


def corners(shape: dict) -> list[tuple[float, float]]:
    """The points of a shape that must lie inside its image."""
    if shape["type"] == "box":
        x, y = shape["x"], shape["y"]
        return [(x, y), (x + shape["w"], y + shape["h"])]
    if shape["type"] == "polygon":
        return [(x, y) for x, y in shape["points"]]
    return [(shape["x"], shape["y"])]
