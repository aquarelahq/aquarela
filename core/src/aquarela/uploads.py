"""Rules for image files added from the app: limits, names and formats."""

import os
import unicodedata
import warnings
from dataclasses import dataclass
from typing import BinaryIO

from PIL import Image

from aquarela.folders import RESERVED, UNSAFE

MAX_STEM = 100
PIXEL_LIMIT = 178_956_970
EXTENSIONS = {
    "JPEG": {"jpg", "jpeg"},
    "PNG": {"png"},
    "WEBP": {"webp"},
    "BMP": {"bmp"},
}
TURNED = {5, 6, 7, 8}  # EXIF orientations that turn the image by 90 degrees
ORIENTATION = 0x0112


@dataclass(frozen=True)
class Limits:
    files: int
    bytes: int


def limits_from_env() -> Limits:
    """`AQUARELA_MAX_UPLOAD_FILES` and `AQUARELA_MAX_UPLOAD_BYTES`, for tests."""
    return Limits(
        files=int(os.environ.get("AQUARELA_MAX_UPLOAD_FILES") or 100),
        bytes=int(os.environ.get("AQUARELA_MAX_UPLOAD_BYTES") or 104_857_600),
    )


def clean_name(sent: str) -> str | None:
    """The stored name of a sent file name, or `None` when it has no extension."""
    name = sent.replace("\\", "/").rsplit("/", 1)[-1]
    name = unicodedata.normalize("NFC", name)
    name = UNSAFE.sub("-", name).strip(". ")
    stem, dot, extension = name.rpartition(".")
    if not dot or not extension:
        return None
    stem = stem[:MAX_STEM].rstrip(". ")
    if not stem or stem.split(".", 1)[0].rstrip(" ").lower() in RESERVED:
        stem = "image"
    return f"{stem}.{extension}"


def name_key(name: str) -> str:
    """Names that are the same on a case-insensitive file system share a key."""
    return unicodedata.normalize("NFC", name).casefold()


class Unsupported(Exception):
    """The file is not a readable JPEG, PNG, WebP or BMP matching its extension."""


def image_size(file: BinaryIO, name: str) -> tuple[int, int]:
    """Width and height as a browser shows them, or `Unsupported`."""
    extension = name.rsplit(".", 1)[-1].lower()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            file.seek(0)
            with Image.open(file) as image:
                fmt, (width, height) = image.format, image.size
                if extension not in EXTENSIONS.get(fmt or "", set()):
                    raise Unsupported
                if not 1 <= width * height <= PIXEL_LIMIT:
                    raise Unsupported
                if fmt == "PNG":
                    image.verify()  # checks every chunk's CRC
                    file.seek(0)
                    with Image.open(file) as again:
                        again.load()
                else:
                    image.load()
                turned = fmt == "JPEG" and _orientation(image) in TURNED
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise Unsupported from exc
    return (height, width) if turned else (width, height)


def _orientation(image: Image.Image) -> int | None:
    """The EXIF orientation, or `None` when it is missing or cannot be read."""
    try:
        return image.getexif().get(ORIENTATION)
    except Exception:  # noqa: BLE001 - unreadable EXIF never rejects the file
        return None
