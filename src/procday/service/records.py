"""Record use cases: create, edit, delete, list records and manage their tags."""

from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import List, Optional, Tuple

from procday.domain.item import Recorder
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext, as_kind, of_kind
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
    ) -> Optional[Recorder]:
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
            begin_date=record_date or date.today(),
            record_class=normalize_record_class(record_class),
            tags=normalize_tags(tags),
        )
        logger.info(f"Service: creating record '{title}' for user {user_id}")
        with self._ctx.items() as repo:
            return repo.create(record)

    def update_record(self, record_id: int, **fields) -> Optional[Recorder]:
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
            raise ValueError("record_date must not be empty")
        if "tags" in fields:
            fields["tags"] = normalize_tags(fields["tags"])
        if "record_class" in fields:
            fields["record_class"] = normalize_record_class(fields["record_class"])
        with self._ctx.items() as repo:
            record = as_kind(repo.get(record_id), Recorder)
            if record is None:
                return None
            return repo.update(replace(record, **fields))

    def delete_record(self, record_id: int) -> Optional[Recorder]:
        with self._ctx.items() as repo:
            if as_kind(repo.get(record_id), Recorder) is None:
                return None
            return repo.delete(record_id)

    def list_records(
        self, user_id: int, start_date: date, end_date: date, *, tag: Optional[str] = None
    ) -> List[Recorder]:
        """Records dated within the inclusive range, sorted by date and id; the tag filter is optional."""
        if end_date < start_date:
            raise ValueError("end_date must not be before start_date")
        name = normalize_tag(tag) if tag else None
        found = [
            record
            for record in self._user_records(user_id)
            if start_date <= record.begin_date <= end_date and (name is None or name in record.tags)
        ]
        return sorted(found, key=lambda record: (record.begin_date, record.id))

    def list_tags(self, user_id: int) -> List[Tuple[str, int]]:
        """Tags used by the user's records with usage counts, most used first."""
        counts = Counter(tag for record in self._user_records(user_id) for tag in record.tags)
        return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))

    def rename_tag(self, user_id: int, old_name: str, new_name: str) -> int:
        """Rename a tag on the user's records; returns how many records changed."""
        old = normalize_tag(old_name)
        new = normalize_tag(new_name)
        if not old or not new:
            raise ValueError("tag names must not be empty")
        if old == new:
            return 0
        changed = 0
        with self._ctx.items() as repo:
            for record in of_kind(repo.list_by_type(user_id, "recorder"), Recorder):
                if old not in record.tags:
                    continue
                tags = normalize_tags([new if tag == old else tag for tag in record.tags])
                if repo.update(replace(record, tags=tags)) is not None:
                    changed += 1
        return changed

    def _user_records(self, user_id: int) -> List[Recorder]:
        with self._ctx.items() as repo:
            return of_kind(repo.list_by_type(user_id, "recorder"), Recorder)
