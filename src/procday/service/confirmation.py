"""Confirmation of sensitive requests (user story Confirm 01).

A handler names the requests it finds sensitive (`Handler.confirmation`). The service does not run
such a request: it holds it under a single-use token and raises ConfirmationRequired with the
handler's question. `Service.confirm(token)` later runs the held request.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from procday.domain.errors import ConfirmationRequired, NotFoundError
from procday.logging.logging import get_logger
from procday.persistence.interface import UnitOfWork
from procday.service.clock import Clock
from procday.service.handlers import Handler
from procday.service.requests import Request

logger = get_logger(__name__)

CONFIRMATION_LIFETIME = timedelta(minutes=5)


@dataclass(frozen=True)
class Held:
    """A request waiting for the user, and the question they were asked about it."""

    request: Request
    question: str
    expires_at: datetime


class Confirmations:
    """Requests waiting for the user's yes. When disabled, nothing is ever held."""

    def __init__(self, clock: Clock, enabled: bool) -> None:
        self._clock = clock
        self._enabled = enabled
        self._held: dict[str, Held] = {}

    def check(self, handler: Handler, request: Request, uow: UnitOfWork) -> None:
        """Hold the request and raise ConfirmationRequired when its handler finds it sensitive."""
        if not self._enabled:
            return
        question = handler.confirmation(request, uow)
        if question is None:
            return
        self._drop_expired()
        token = secrets.token_urlsafe(16)
        self._held[token] = Held(request, question, self._clock.now() + CONFIRMATION_LIFETIME)
        logger.info(f"Confirmations: holding {request.action.value} {request.topic.label} {request.item_id}")
        raise ConfirmationRequired(token, question)

    def take(self, token: str) -> Held:
        """The held request, removed so its token works once; NotFoundError when unknown or expired."""
        self._drop_expired()
        held = self._held.pop(token, None)
        if held is None:
            logger.warning("Confirmations: unknown or expired token")
            raise NotFoundError("confirmation not found or expired")
        logger.info(f"Confirmations: confirmed {held.request.action.value} {held.request.topic.label} "
                    f"{held.request.item_id}")
        return held

    def _drop_expired(self) -> None:
        now = self._clock.now()
        self._held = {token: held for token, held in self._held.items() if held.expires_at > now}
