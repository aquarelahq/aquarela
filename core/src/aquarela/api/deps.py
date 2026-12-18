from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Connection

from aquarela.db.sql.uow import SqlUnitOfWork
from aquarela.domain.ports import UnitOfWork


def _get_conn(request: Request) -> Iterator[Connection]:
    """One transaction per request: commits on success, rolls back on error."""
    with request.app.state.engine.begin() as conn:
        yield conn


def get_uow(request: Request) -> UnitOfWork:
    """The composition root: the only place that picks the SQL adapters."""
    return SqlUnitOfWork(request.app.state.engine)


Conn = Annotated[Connection, Depends(_get_conn)]
Uow = Annotated[UnitOfWork, Depends(get_uow)]
