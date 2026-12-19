"""Use cases of images."""

import os
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from PIL import Image as PILImage

from aquarela import thumbnails
from aquarela.domain.errors import InvalidInput, NotFound, StorageError
from aquarela.domain.model import STATUSES, Image, ImagePage
from aquarela.domain.ports import UnitOfWork
from aquarela.ids import new_id, now_ms
from aquarela.uploads import Unsupported, clean_name, image_size, name_key


def list_images(
    uow: UnitOfWork, pid: str, status: str | None, cursor: str | None, limit: int
) -> ImagePage:
    with uow:
        uow.projects.get(pid)
        return uow.images.page(pid, status, cursor, limit)


def list_images_with_shapes(
    uow: UnitOfWork, pid: str, status: str | None, cursor: str | None, limit: int
) -> tuple[ImagePage, dict[str, list[dict]]]:
    """One page of images and the shapes of each, in two queries."""
    with uow:
        uow.projects.get(pid)
        page = uow.images.page(pid, status, cursor, limit)
        return page, uow.annotations.shapes_of([i.id for i in page.items])


def thumbnail(uow: UnitOfWork, iid: str) -> bytes:
    """The JPEG thumbnail of an image, made once and then read from the cache."""
    with uow:
        image = uow.images.get(iid)
    path = image_file(uow, iid)
    cached = thumbnails.cached_path(image.project_id, iid)
    try:
        return cached.read_bytes()
    except OSError:
        pass
    try:
        data = thumbnails.render(path, image.width, image.height)
    except (OSError, SyntaxError, ValueError, PILImage.DecompressionBombError):
        raise NotFound("The file is no longer a readable image.") from None
    thumbnails.store(cached, data)
    return data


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


@dataclass
class SentFile:
    """A file part of an upload: its name as sent, its size and its bytes."""

    name: str
    size: int
    file: BinaryIO


@dataclass
class Failure:
    file: str
    code: str
    message: str


@dataclass
class Upload:
    added: list[Image] = field(default_factory=list)
    failed: list[Failure] = field(default_factory=list)


_upload_lock = threading.Lock()


def project_folder(uow: UnitOfWork, pid: str) -> Path:
    """The folder of an existing project, or `NotFound`."""
    with uow:
        return Path(uow.projects.get(pid).path)


def add_images(
    uow: UnitOfWork, pid: str, folder: Path, files: list[SentFile], max_bytes: int
) -> Upload:
    """Copy each acceptable file into the project folder and store its row.

    Files are handled one by one, so one bad file never stops the others.
    """
    if not folder.is_dir():
        raise StorageError("The project folder is missing.")
    result = Upload()
    with _upload_lock:  # one upload at a time, so two can never take one name
        taken = _taken_names(uow, pid, folder)
        for sent in files:
            try:
                image = _add_one(uow, pid, folder, sent, max_bytes, taken)
            except _Rejected as exc:
                result.failed.append(Failure(sent.name, exc.code, str(exc)))
            else:
                taken.add(name_key(image.name))
                result.added.append(image)
    return result


class _Rejected(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _taken_names(uow: UnitOfWork, pid: str, folder: Path) -> set[str]:
    with uow:
        names = uow.images.names(pid)
    try:
        names += os.listdir(folder)
    except OSError as exc:
        raise StorageError("The project folder cannot be read.") from exc
    return {name_key(n) for n in names}


def _add_one(
    uow: UnitOfWork,
    pid: str,
    folder: Path,
    sent: SentFile,
    max_bytes: int,
    taken: set[str],
) -> Image:
    if sent.size > max_bytes:
        raise _Rejected("file_too_large", "The file is over the size limit.")
    name = clean_name(sent.name)
    unsupported = "Only JPEG, PNG, WebP and BMP images with a matching extension."
    if name is None:
        raise _Rejected("unsupported_file", unsupported)
    try:
        width, height = image_size(sent.file, name)
    except Unsupported:
        raise _Rejected("unsupported_file", unsupported) from None
    if name_key(name) in taken:
        raise _Rejected("name_taken", "The project already has a file with that name.")
    now = now_ms()
    image = Image(new_id(), pid, name, width, height, "todo", now, now)
    try:
        _write(sent.file, folder, name)
    except FileExistsError:
        raise _Rejected("name_taken", "The folder already has that name.") from None
    except OSError:
        raise _Rejected("storage_error", "The file cannot be written.") from None
    try:
        with uow:
            uow.images.add(image)
            uow.commit()
    except Exception:  # noqa: BLE001 - whatever failed, drop the file
        (folder / name).unlink(missing_ok=True)
        raise _Rejected("storage_error", "The image cannot be saved.") from None
    return image


def _write(source: BinaryIO, folder: Path, name: str) -> None:
    """Write under a temporary name, then claim `name` without overwriting."""
    temp = folder / f".aquarela-{new_id()}"
    final = folder / name
    try:
        source.seek(0)
        with open(temp, "xb") as out:
            shutil.copyfileobj(source, out)
        try:
            os.link(temp, final)  # fails if the name exists, in any letter case
        except FileExistsError:
            raise
        except OSError:  # no hard links on this disk: claim the name, then move
            os.close(os.open(final, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            os.replace(temp, final)
    finally:
        temp.unlink(missing_ok=True)
