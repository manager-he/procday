"""Record handler: create, edit, delete, and list records."""

from dataclasses import replace
from typing import Any, List, Mapping

from procday.domain.errors import InvalidInputError
from procday.domain.item import Recorder
from procday.domain.kinds import RECORD
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.clock import Clock
from procday.service.handlers.base import ItemHandler
from procday.service.requests import Request


def _stored_names(fields: Mapping[str, Any]) -> dict:
    """Callers say record_date; the record keeps it as begin_date."""
    values = dict(fields)
    if "record_date" in values:
        values["begin_date"] = values.pop("record_date")
    return values


class RecordHandler(ItemHandler[Recorder]):
    """List filters: start and end (required) and tag."""

    topic = RECORD

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def _build(self, uow: UnitOfWork, user_id: int, fields: Mapping[str, Any]) -> Recorder:
        values = _stored_names(fields)
        if values.get("begin_date") is None:
            values["begin_date"] = self._clock.today()
        return Recorder(user_id=user_id, **values)

    def _apply(self, item: Recorder, fields: Mapping[str, Any]) -> Recorder:
        values = _stored_names(fields)
        if "begin_date" in values and values["begin_date"] is None:
            raise InvalidInputError("record_date must not be empty")
        return replace(item, **values)

    def _list(self, request: Request[Recorder], uow: UnitOfWork) -> List[Recorder]:
        values = request.values
        query = ItemQuery(RECORD, request.user_id, start=values["start"], end=values["end"], tag=values.get("tag"))
        newest = values.get("order") == "newest"
        return sorted(uow.items.find(query), key=lambda record: (record.begin_date, record.id), reverse=newest)
