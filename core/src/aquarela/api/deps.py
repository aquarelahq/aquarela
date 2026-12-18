from typing import Annotated

from fastapi import Depends, Request

from aquarela.db.sql.uow import SqlUnitOfWork
from aquarela.domain.ports import UnitOfWork


def get_uow(request: Request) -> UnitOfWork:
    """The composition root: the only place that picks the SQL adapters."""
    return SqlUnitOfWork(request.app.state.engine)


Uow = Annotated[UnitOfWork, Depends(get_uow)]
