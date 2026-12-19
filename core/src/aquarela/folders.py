import os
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
