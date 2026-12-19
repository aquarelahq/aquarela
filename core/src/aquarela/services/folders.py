"""Use case of browsing local folders to pick a project folder."""

from dataclasses import dataclass

from aquarela.domain.ports import UnitOfWork
from aquarela.folders import Listing, list_folder, resolve_folder


@dataclass
class Browse:
    """A listing with the project, if any, that uses each folder."""

    listing: Listing
    projects: dict[str, str]  # resolved path -> project id, the oldest one

    def project_id(self, path: object) -> str | None:
        return self.projects.get(str(path))


def browse(uow: UnitOfWork, path: str | None) -> Browse:
    """List the folder at `path`, or the home folder when it is missing or empty."""
    listing = list_folder(resolve_folder(path or "~"))
    projects: dict[str, str] = {}
    with uow:
        for project in uow.projects.get_all():
            projects.setdefault(project.path, project.id)
    return Browse(listing, projects)
