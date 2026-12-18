import os
import time
from pathlib import Path

from PIL import Image

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def new_id() -> str:
    """A ULID: 48 bits of Unix milliseconds plus 80 random bits, Crockford base32."""
    value = (int(time.time() * 1000) << 80) | int.from_bytes(os.urandom(10))
    return "".join(_ALPHABET[(value >> shift) & 31] for shift in range(125, -1, -5))


def now_ms() -> int:
    return int(time.time() * 1000)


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
