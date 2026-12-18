"""Request fields shared by several routes."""

from typing import Annotated

from pydantic import AfterValidator, Field


def _not_blank(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("must not be blank")
    return v


NonBlank = Annotated[str, Field(min_length=1), AfterValidator(_not_blank)]
