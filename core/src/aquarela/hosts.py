"""Answer only requests addressed to this machine, against DNS rebinding."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from aquarela.errors import body

ALLOWED = {"localhost", "127.0.0.1", "[::1]"}


def host_name(host: str) -> str:
    """Drop the port from a Host header value and lowercase it."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[: host.find("]") + 1]
    return host.split(":", 1)[0]


class AllowedHosts:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            host = Headers(scope=scope).get("host", "")
            if host_name(host) not in ALLOWED:
                message = "This server only answers requests for localhost."
                response = JSONResponse(body("invalid_host", message), status_code=400)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
