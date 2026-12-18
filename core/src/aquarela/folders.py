from pathlib import Path

from PIL import Image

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
