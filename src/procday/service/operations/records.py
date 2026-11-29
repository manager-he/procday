"""Record operations (Recorder 01-04)."""

from decimal import Decimal
from typing import Annotated, Optional

from pydantic import Field

from procday.domain.item import RECORD_CLASS_DEFAULT
from procday.domain.kinds import RECORD
from procday.service.operations.base import (
    Fields,
    Notes,
    Tags,
    Title,
    WindowEnd,
    WindowStart,
    choice,
    day,
    item_operations,
)
from procday.service.vocabulary import RECORD_ORDERS

Amount = Annotated[Decimal, Field(description="Amount, such as \"12.50\".")]
Unit = Annotated[str, Field(description="Unit of the value, such as USD or minutes.")]


class _RecordDetails(Fields):
    description: Notes = None
    record_date: day("Day it happened; default today.") = None
    record_class: Annotated[Optional[str], Field(description=f"Category; default \"{RECORD_CLASS_DEFAULT}\".")] = None
    tags: Tags = None


class CreateRecord(_RecordDetails):
    """Record something that happened, with a value and unit, such as 12.50 USD for lunch or 30 minutes of
    running."""

    title: Title
    value: Amount
    unit: Unit


class UpdateRecord(_RecordDetails):
    """Change a record; only the fields given change and null clears a field."""

    title: Optional[str] = None
    value: Optional[Amount] = None
    unit: Optional[Unit] = None


class FindRecords(Fields):
    """Find records (things that happened, with a value and unit such as money spent or minutes) between
    two days, optionally by tag."""

    start: WindowStart
    end: WindowEnd
    tag: Optional[str] = None
    order: choice(RECORD_ORDERS, "Sort order.") = None


OPERATIONS = item_operations(RECORD, find=FindRecords, create=CreateRecord, update=UpdateRecord)
