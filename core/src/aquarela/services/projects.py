"""Use cases of projects."""

from pathlib import Path

from aquarela.domain.errors import InvalidPath, NotFound
from aquarela.domain.model import STATUSES, Image, Project
from aquarela.domain.ports import UnitOfWork
from aquarela.folders import scan
from aquarela.ids import new_id, now_ms


def list_projects(uow: UnitOfWork) -> list[tuple[Project, dict[str, int]]]:
    """Every project, oldest first, with how many of its images have each status."""
    with uow:
        counts = uow.images.count_by_status_per_project()
        return [
            (p, counts.get(p.id, dict.fromkeys(STATUSES, 0)))
            for p in uow.projects.get_all()
        ]


def get_project(uow: UnitOfWork, pid: str) -> Project:
    with uow:
        return uow.projects.get(pid)


def project_detail(uow: UnitOfWork, pid: str) -> tuple[Project, dict[str, int]]:
    """The project and how many of its images have each status."""
    with uow:
        return uow.projects.get(pid), uow.images.count_by_status(pid)


def create_project(uow: UnitOfWork, name: str, path: str) -> Project:
    """Create a project for the folder at `path` with the images found in it."""
    root = Path(path).expanduser()
    if not root.is_dir():
        raise InvalidPath("The path is not a folder.")
    return _create(uow, name, root.resolve())


def open_folder(uow: UnitOfWork, root: Path) -> Project:
    """The project for an absolute folder path, created and scanned the first time."""
    with uow:
        try:
            return uow.projects.get_by_path(str(root))
        except NotFound:
            pass
    return _create(uow, root.name or str(root), root)


def rename_project(uow: UnitOfWork, pid: str, name: str) -> Project:
    with uow:
        project = uow.projects.get(pid)
        project.name = name
        project.updated_at = now_ms()
        uow.projects.update(project)
        uow.commit()
        return project


def delete_project(uow: UnitOfWork, pid: str) -> None:
    with uow:
        uow.projects.delete(pid)
        uow.commit()


def _create(uow: UnitOfWork, name: str, root: Path) -> Project:
    found = scan(root)
    now = now_ms()
    project = Project(new_id(), name, str(root), now, now)
    with uow:
        uow.projects.add(project)
        for file, width, height in found:
            image = Image(new_id(), project.id, file, width, height, "todo", now, now)
            uow.images.add(image)
        uow.commit()
    return project
