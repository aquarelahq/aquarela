"""Use cases of images."""

from pathlib import Path

from aquarela.domain.errors import InvalidInput, NotFound
from aquarela.domain.model import STATUSES, Image, ImagePage
from aquarela.domain.ports import UnitOfWork
from aquarela.ids import now_ms


def list_images(
    uow: UnitOfWork, pid: str, status: str | None, cursor: str | None, limit: int
) -> ImagePage:
    with uow:
        uow.projects.get(pid)
        return uow.images.page(pid, status, cursor, limit)


def get_image(uow: UnitOfWork, iid: str) -> Image:
    with uow:
        return uow.images.get(iid)


def image_file(uow: UnitOfWork, iid: str) -> Path:
    """The file of an image, which must still be inside its project folder."""
    with uow:
        image = uow.images.get(iid)
        project = uow.projects.get(image.project_id)
    root = Path(project.path)
    path = (root / image.name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise NotFound("The file is missing on disk.")
    return path


def change_status(uow: UnitOfWork, iid: str, status: str) -> Image:
    if status not in STATUSES:
        raise InvalidInput(f"status: must be one of {', '.join(STATUSES)}")
    with uow:
        image = uow.images.get(iid)
        image.status = status
        image.updated_at = now_ms()
        uow.images.update(image)
        uow.commit()
        return image
