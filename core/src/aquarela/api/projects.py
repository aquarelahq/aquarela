from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from aquarela.api.deps import Uow
from aquarela.api.schemas import NonBlank
from aquarela.domain.model import Project
from aquarela.services import projects

router = APIRouter(prefix="/api/projects")


class Name(BaseModel):
    name: NonBlank


class ProjectIn(Name):
    path: str = Field(min_length=1)


def project_out(p: Project) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "path": p.path,
        "created_at": p.created_at,
        "updated_at": p.updated_at,
    }


@router.get("")
def list_projects(uow: Uow) -> list[dict]:
    return [
        {**project_out(p), "image_counts": counts}
        for p, counts in projects.list_projects(uow)
    ]


@router.post("", status_code=201)
def create_project(data: ProjectIn, uow: Uow) -> dict:
    return project_out(projects.create_project(uow, data.name, data.path))


@router.get("/{pid}")
def project_detail(pid: str, uow: Uow) -> dict:
    project, counts = projects.project_detail(uow, pid)
    return {**project_out(project), "image_counts": counts}


@router.patch("/{pid}")
def rename_project(pid: str, data: Name, uow: Uow) -> dict:
    return project_out(projects.rename_project(uow, pid, data.name))


@router.delete("/{pid}", status_code=204)
def delete_project(pid: str, uow: Uow) -> Response:
    projects.delete_project(uow, pid)
    return Response(status_code=204)
