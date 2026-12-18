from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from aquarela.domain.errors import (
    ClassInUse,
    Conflict,
    DomainError,
    InvalidInput,
    InvalidPath,
    KeyTaken,
    NameTaken,
    NotFound,
    VersionConflict,
)

HTTP = {
    NotFound: (404, "not_found"),
    NameTaken: (409, "name_taken"),
    KeyTaken: (409, "key_taken"),
    ClassInUse: (409, "class_in_use"),
    VersionConflict: (409, "version_conflict"),
    Conflict: (409, "conflict"),
    InvalidInput: (422, "invalid_request"),
    InvalidPath: (422, "invalid_path"),
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status, self.code, self.message = status, code, message


def body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(body(exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        kind = next(k for k in type(exc).__mro__ if k in HTTP)
        status, code = HTTP[kind]
        return JSONResponse(body(code, str(exc)), status_code=status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"][1:])
        return JSONResponse(
            body("invalid_request", f"{where}: {first['msg']}".strip(": ")),
            status_code=422,
        )
