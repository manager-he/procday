from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Recurrence:
	user_id: int
	frequency: str = "weekly"
	interval: int = 1
	end_date: Optional[date] = None
	max_occurrences: Optional[int] = None
	id: Optional[int] = None


@dataclass(frozen=True)
class RecurrenceRule:
	frequency: str = "weekly"
	interval: int = 1
	end_date: Optional[date] = None
	max_occurrences: Optional[int] = None
