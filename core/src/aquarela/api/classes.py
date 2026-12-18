from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from aquarela.api.deps import Uow
from aquarela.api.schemas import Color, Key, NonBlank
from aquarela.domain.errors import InvalidInput
from aquarela.domain.model import LabelClass
from aquarela.services import classes, projects

router = APIRouter(prefix="/api/projects/{pid}/classes")


class ClassIn(BaseModel):
    name: NonBlank
    color: Color
    key: Key | None = None


class ClassPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    color: Color | None = None
    key: Key | None = None
    position: int | None = Field(default=None, ge=0)

    def changes(self) -> dict[str, str | None]:
        """The fields sent, with null and blank values rejected where not allowed."""
        sent = self.model_fields_set
        if ("name" in sent and self.name is None) or (
            "color" in sent and self.color is None
        ):
            raise InvalidInput("name and color cannot be null.")
        changes = {f: getattr(self, f) for f in ("name", "color", "key") if f in sent}
        if "name" in changes:
            changes["name"] = changes["name"].strip()
            if not changes["name"]:
                raise InvalidInput("name: must not be blank")
        return changes


def existing_project(pid: str, uow: Uow) -> None:
    """Answer 404 for a missing project before the body is checked."""
    projects.get_project(uow, pid)


def class_out(c: LabelClass) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "color": c.color,
        "key": c.key,
        "position": c.position,
    }


ProjectChecked = [Depends(existing_project)]


@router.get("", dependencies=ProjectChecked)
def list_classes(pid: str, uow: Uow) -> list[dict]:
    return [class_out(c) for c in classes.list_classes(uow, pid)]


@router.post("", status_code=201, dependencies=ProjectChecked)
def create_class(pid: str, data: ClassIn, uow: Uow) -> dict:
    return class_out(classes.create_class(uow, pid, data.name, data.color, data.key))


@router.patch("/{cid}", dependencies=ProjectChecked)
def update_class(pid: str, cid: str, data: ClassPatch, uow: Uow) -> dict:
    changed = classes.update_class(uow, pid, cid, data.changes(), data.position)
    return class_out(changed)


@router.delete("/{cid}", status_code=204, dependencies=ProjectChecked)
def delete_class(pid: str, cid: str, uow: Uow) -> Response:
    classes.delete_class(uow, pid, cid)
    return Response(status_code=204)
