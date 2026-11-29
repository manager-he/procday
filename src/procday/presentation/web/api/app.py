"""Builds the FastAPI app around a service: routes, error mapping, host checking, and the optional built
frontend."""

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import Scope

from procday.domain.errors import (
    ConfirmationRequired,
    ConflictError,
    InvalidInputError,
    ModelUnavailableError,
    NotFoundError,
    ProcdayError,
)
from procday.logging.logging import get_logger
from procday.presentation.web.api.assistant import LockedAssistant
from procday.presentation.web.api.assistant import router as assistant_router
from procday.presentation.web.api.routes import router
from procday.presentation.web.api.schemas import (
    ConfirmationRequiredOut,
    PendingConfirmationOut,
)
from procday.service.assistant.interface import AssistantInterface
from procday.service.interface import ServiceInterface
from procday.service.timing import TimedService

logger = get_logger(__name__)

# The names this machine answers to. Any other Host header is refused, so a page on another site that
# re-resolves its own name to 127.0.0.1 (DNS rebinding) cannot reach the API.
LOCAL_HOSTS = ("localhost", "127.0.0.1")

# Most specific first; any other ProcdayError is a plain 400.
_STATUS = ((NotFoundError, 404), (ConflictError, 409), (InvalidInputError, 422), (ModelUnavailableError, 503),
           (ProcdayError, 400))


def _procday_error(_request: Request, error: Exception) -> JSONResponse:
    code = next(code for kind, code in _STATUS if isinstance(error, kind))
    return JSONResponse(status_code=code, content={"detail": str(error)})


def _confirmation_required(_request: Request, error: Exception) -> JSONResponse:
    """A held call: 428 with the service's question and the token that runs it."""
    assert isinstance(error, ConfirmationRequired)
    body = ConfirmationRequiredOut(detail=error.message,
                                   confirmation=PendingConfirmationOut(token=error.token, question=error.message))
    return JSONResponse(status_code=status.HTTP_428_PRECONDITION_REQUIRED, content=body.model_dump())


def _too_deep(request: Request, _error: Exception) -> JSONResponse:
    """A body nested beyond what the JSON decoder can recurse into is bad input, not a server failure."""
    logger.warning(f"Web: {request.method} {request.url.path} body nested too deeply")
    return JSONResponse(status_code=422, content={"detail": "request body is nested too deeply"})


class FrontendFiles(StaticFiles):
    """A frontend. Unknown page paths (no file extension, outside /api) get index.html, so a frontend can
    route on the client (e.g. /tasks/3) without the backend knowing its pages. Pages are revalidated on
    every load: every frontend lives at the same address, so after `--frontend` changes, a browser must
    not keep showing the previous one from its cache."""

    async def get_response(self, path: str, scope: Scope):
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            last = path.rsplit("/", 1)[-1]
            if error.status_code != 404 or path == "api" or path.startswith("api/") or "." in last:
                raise
            response = await super().get_response("index.html", scope)
        if response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(service: Optional[ServiceInterface], frontend_dir: Optional[Path] = None,
               assistant: Optional[AssistantInterface] = None) -> FastAPI:
    """The API under /api. If `frontend_dir` holds a frontend (an index.html), it is served at /.
    `service` may be None only to read the OpenAPI schema; requests then fail.
    Items come back with day counts, so the service is wrapped in TimedService. Without `assistant`,
    the assistant endpoints say it is unavailable."""
    app = FastAPI(title="ProcDay", version="0.1.0")
    app.state.service = TimedService(service) if service is not None else None
    app.state.assistant = LockedAssistant(assistant) if assistant is not None else None
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOCAL_HOSTS))
    app.add_exception_handler(ConfirmationRequired, _confirmation_required)
    app.add_exception_handler(ProcdayError, _procday_error)
    app.add_exception_handler(RecursionError, _too_deep)
    app.include_router(router)
    app.include_router(assistant_router)
    if frontend_dir is not None and (frontend_dir / "index.html").is_file():
        app.mount("/", FrontendFiles(directory=frontend_dir, html=True), name="frontend")
    return app
