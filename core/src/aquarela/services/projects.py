"""Use cases of projects."""

from pathlib import Path

from aquarela.domain.errors import NotFound, PathTaken
from aquarela.domain.model import Image, ImageStats, Project, ProjectSummary
from aquarela.domain.ports import UnitOfWork
from aquarela.folders import resolve_folder, scan
from aquarela.ids import new_id, now_ms


def list_projects(uow: UnitOfWork) -> list[ProjectSummary]:
    """Every project, oldest first, with the summary of its images."""
    with uow:
        stats = uow.images.stats_per_project()
        return [
            _summary(p, stats.get(p.id, ImageStats())) for p in uow.projects.get_all()
        ]


def get_project(uow: UnitOfWork, pid: str) -> Project:
    with uow:
        return uow.projects.get(pid)


def project_detail(uow: UnitOfWork, pid: str) -> ProjectSummary:
    """The project with the summary of its images."""
    with uow:
        return _summary(uow.projects.get(pid), uow.images.stats(pid))


def _summary(project: Project, stats: ImageStats) -> ProjectSummary:
    """`edited_at` is the latest change to the project, its images or its labels."""
    return ProjectSummary(
        project=project,
        image_counts=stats.counts,
        edited_at=max(project.updated_at, stats.last_edited_at or 0),
        cover_image_id=stats.cover_image_id,
        first_unlabeled_image_id=stats.first_unlabeled_image_id,
    )


def create_project(uow: UnitOfWork, name: str, path: str) -> Project:
    """Create a project for the folder at `path` with the images found in it.

    A folder holds at most one project, compared by resolved path.
    """
    root = resolve_folder(path)
    with uow:
        try:
            taken = uow.projects.get_by_path(str(root))
        except NotFound:
            pass
        else:
            raise PathTaken(taken.id)
    return _create(uow, name, root)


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
