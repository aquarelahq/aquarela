"""Request fields shared by several routes."""

import re
from typing import Annotated

from pydantic import AfterValidator, Field

COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
KEY = re.compile(r"^[1-9]$")


def _not_blank(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("must not be blank")
    return v


def _matches(pattern: re.Pattern, what: str):
    def check(v: str | None) -> str | None:
        if v is not None and not pattern.match(v):
            raise ValueError(what)
        return v

    return AfterValidator(check)


NonBlank = Annotated[str, Field(min_length=1), AfterValidator(_not_blank)]
Color = Annotated[
    str, _matches(COLOR, "must look like #e86a92"), AfterValidator(str.lower)
]
Key = Annotated[str, _matches(KEY, "must be a digit from 1 to 9")]
