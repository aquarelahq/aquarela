import os
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from aquarela.domain.errors import InvalidPath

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


def resolve_folder(path: str) -> Path:
    """The absolute, resolved folder at `path`, which may start with `~`.

    Raises `InvalidPath` with a reason when it is not a folder the core can read.
    """
    try:
        expanded = Path(path).expanduser()
    except RuntimeError:
        raise InvalidPath("not_found", "The home folder is not known.") from None
    if not expanded.is_absolute():
        raise InvalidPath("not_absolute", "Use a full path, starting with / or ~.")
    root = expanded.resolve()
    if not root.exists():
        raise InvalidPath("not_found", "The folder does not exist.")
    if not root.is_dir():
        raise InvalidPath("not_a_folder", "The path is not a folder.")
    try:
        with os.scandir(root) as entries:
            next(entries, None)
    except OSError:
        raise InvalidPath("not_readable", "The folder cannot be read.") from None
    return root


LIMIT = 1000


@dataclass
class Listing:
    """The visible subfolders of a folder and the images at its root."""

    path: Path
    folders: list[tuple[str, Path]]
    image_count: int
    truncated: bool


def list_folder(root: Path) -> Listing:
    """List a resolved, readable folder without opening any file.

    Subfolders are sorted by name ignoring case and cut at `LIMIT`. Hidden
    entries, broken symlinks and links that cannot be resolved are skipped.
    """
    folders: list[tuple[str, Path]] = []
    images = 0
    with os.scandir(root) as entries:
        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir():
                    folders.append((entry.name, Path(entry.path).resolve(strict=True)))
                elif entry.is_file() and Path(entry.name).suffix.lower() in EXTENSIONS:
                    images += 1
            except (OSError, RuntimeError):
                continue
    folders.sort(key=lambda f: (f[0].casefold(), f[0]))
    return Listing(root, folders[:LIMIT], images, len(folders) > LIMIT)
