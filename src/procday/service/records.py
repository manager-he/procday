"""Record use cases: create, edit, delete, list records and manage their tags."""

from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import List, Optional, Tuple

from procday.domain.errors import InvalidInputError
from procday.domain.item import Recorder
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext, find_kind, of_kind
from procday.service.validation import (
    RECORD_EDITABLE_FIELDS,
    normalize_record_class,
    normalize_tag,
    normalize_tags,
    require_fields,
    require_text,
    require_title,
    require_value,
)

logger = get_logger(__name__)


class RecordService:
    def __init__(self, ctx: ServiceContext) -> None:
        self._ctx = ctx

    def create_record(
        self,
        user_id: int,
        title: str,
        value: Decimal,
        unit: str,
        *,
        description: str = "",
        record_date: Optional[date] = None,
        record_class: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Recorder:
        """Create a record; title, value, and unit are required and the date defaults to today."""
        require_title(title)
        require_value(value)
        require_text("unit", unit)
        record = Recorder(
            title=title,
            value=value,
            unit=unit.strip(),
            user_id=user_id,
            description=description,
            begin_date=record_date or self._ctx.today(),
            record_class=normalize_record_class(record_class),
            tags=normalize_tags(tags),
        )
        logger.info(f"Service: creating record '{title}' for user {user_id}")
        with self._ctx.unit_of_work() as uow:
            return uow.items.create(record)

    def update_record(self, record_id: int, **fields) -> Recorder:
        """Partially update a record; the same rules as create apply to the changed fields."""
        require_fields(fields, RECORD_EDITABLE_FIELDS)
        if "record_date" in fields:
            fields["begin_date"] = fields.pop("record_date")
        if "title" in fields:
            require_title(fields["title"])
        if "value" in fields:
            require_value(fields["value"])
        if "unit" in fields:
            require_text("unit", fields["unit"])
            fields["unit"] = fields["unit"].strip()
        if "begin_date" in fields and fields["begin_date"] is None:
            raise InvalidInputError("record_date must not be empty")
        if "tags" in fields:
            fields["tags"] = normalize_tags(fields["tags"])
        if "record_class" in fields:
            fields["record_class"] = normalize_record_class(fields["record_class"])
        with self._ctx.unit_of_work() as uow:
            record = find_kind(uow.items.get(record_id), Recorder, f"record {record_id}")
            return uow.items.update(replace(record, **fields))

    def delete_record(self, record_id: int) -> Recorder:
        with self._ctx.unit_of_work() as uow:
            find_kind(uow.items.get(record_id), Recorder, f"record {record_id}")
            return uow.items.delete(record_id)

    def list_records(
        self, user_id: int, start_date: date, end_date: date, *, tag: Optional[str] = None
    ) -> List[Recorder]:
        """Records dated within the inclusive range, sorted by date and id; the tag filter is optional."""
        if end_date < start_date:
            raise InvalidInputError("end_date must not be before start_date")
        name = normalize_tag(tag) if tag else None
        with self._ctx.unit_of_work() as uow:
            records = of_kind(uow.items.list_starting_between(user_id, start_date, end_date, ("recorder",)), Recorder)
        found = [record for record in records if name is None or name in record.tags]
        return sorted(found, key=lambda record: (record.begin_date, record.id))

    def list_tags(self, user_id: int) -> List[Tuple[str, int]]:
        """Tags used by the user's records with usage counts, most used first."""
        with self._ctx.unit_of_work() as uow:
            records = self._user_records(uow, user_id)
        counts = Counter(tag for record in records for tag in record.tags)
        return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))

    def rename_tag(self, user_id: int, old_name: str, new_name: str) -> int:
        """Rename a tag on the user's records; returns how many records changed."""
        old = normalize_tag(old_name)
        new = normalize_tag(new_name)
        if not old or not new:
            raise InvalidInputError("tag names must not be empty")
        if old == new:
            return 0
        changed = 0
        with self._ctx.unit_of_work() as uow:
            for record in self._user_records(uow, user_id):
                if old not in record.tags:
                    continue
                tags = normalize_tags([new if tag == old else tag for tag in record.tags])
                uow.items.update(replace(record, tags=tags))
                changed += 1
        return changed

    def _user_records(self, uow, user_id: int) -> List[Recorder]:
        return of_kind(uow.items.list_by_type(user_id, "recorder"), Recorder)
