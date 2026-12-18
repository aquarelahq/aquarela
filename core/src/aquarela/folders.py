from pathlib import Path

from PIL import Image
from sqlalchemy import Connection

from aquarela.db.repositories.images import ImageRepository
from aquarela.db.repositories.projects import ProjectRepository

EXTENSIONS = {".jpg", ".jpeg", ".png"}


def scan(root: Path) -> list[tuple[str, int, int]]:
    """Find images at the root of `root`: (file name, width, height), sorted.

    Subfolders, hidden files and files Pillow cannot read are skipped.
    """
    found = []
    for entry in root.iterdir():
        if entry.name.startswith(".") or not entry.is_file():
            continue
        if entry.suffix.lower() not in EXTENSIONS:
            continue
        try:
            with Image.open(entry) as img:
                width, height = img.size
        except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
            continue
        found.append((entry.name, width, height))
    return sorted(found)


def create_project(conn: Connection, name: str, root: Path) -> dict:
    """Create a project for the folder `root` and add the images found in it."""
    project = ProjectRepository(conn).create(name, str(root))
    ImageRepository(conn).add_many(project["id"], scan(root))
    return project


def open_folder(conn: Connection, root: Path) -> dict:
    """The project for an absolute folder path, created and scanned the first time."""
    found = ProjectRepository(conn).find_by_path(str(root))
    return found or create_project(conn, root.name or str(root), root)
