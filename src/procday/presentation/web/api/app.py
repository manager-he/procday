"""Builds the FastAPI app around a service: routes, error mapping, and the optional built frontend."""

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.types import Scope

from procday.domain.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    ProcdayError,
)
from procday.presentation.web.api.routes import router
from procday.service.interface import ServiceInterface
from procday.service.timing import TimedService

# Most specific first; any other ProcdayError is a plain 400.
_STATUS = ((NotFoundError, 404), (ConflictError, 409), (InvalidInputError, 422), (ProcdayError, 400))


def _procday_error(_request: Request, error: Exception) -> JSONResponse:
    code = next(code for kind, code in _STATUS if isinstance(error, kind))
    return JSONResponse(status_code=code, content={"detail": str(error)})


class FrontendFiles(StaticFiles):
    """A built frontend. Unknown page paths (no file extension, outside /api) get index.html, so a
    frontend can route on the client (e.g. /tasks/3) without the backend knowing its pages."""

    async def get_response(self, path: str, scope: Scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            last = path.rsplit("/", 1)[-1]
            if error.status_code != 404 or path == "api" or path.startswith("api/") or "." in last:
                raise
            return await super().get_response("index.html", scope)


def create_app(service: Optional[ServiceInterface], frontend_dir: Optional[Path] = None) -> FastAPI:
    """The API under /api. If `frontend_dir` holds a built frontend (an index.html), it is served at /.
    `service` may be None only to read the OpenAPI schema; requests then fail.
    Items come back with day counts, so the service is wrapped in TimedService."""
    app = FastAPI(title="ProcDay", version="0.1.0")
    app.state.service = TimedService(service) if service is not None else None
    app.add_exception_handler(ProcdayError, _procday_error)
    app.include_router(router)
    if frontend_dir is not None and (frontend_dir / "index.html").is_file():
        app.mount("/", FrontendFiles(directory=frontend_dir, html=True), name="frontend")
    return app
