"""The service API the presentation layer uses.

The app has one user. Call `user()` on start and `set_up_user(name)` on first launch; every other call
acts for that user, so none of them takes a user id (storage still records it on every row).

Every call is about a typed topic, and the topic decides the result type:
    item kinds   TASK, EVENT, REMINDER, RECORD          (procday.domain.kinds)
    reports      AGENDA, DAILY_AGENDA, WEEKLY_SUMMARY, MONTHLY_OVERVIEW, TAGS, UNITS   (procday.service.topics)

Fields, filters, and parameters are keyword arguments; each (topic, action) accepts its own names
(see procday.service.requests.SPECS) and anything else raises InvalidInputError.

Item fields (create / update; * = required on create):
    TASK      title*, description, target_date, target_time, ddl_date, ddl_time, tags, priority,
              recurrence (create only), status (update only: todo | completed)
    EVENT     title*, description, begin_date, begin_time, end_date, end_time, tags, location, link,
              recurrence (create only), status (update only: todo | in progress | completed | missed)
    REMINDER  title*, description, begin_date, begin_time, tags, status (update only: todo | completed)
    RECORD    title*, value*, unit*, description, record_date (defaults to today), record_class, tags
On update, a field left out keeps its value and a field passed as None is cleared.

Item list filters, and the order lists come in:
    TASK      start, end | days (from today; default today and the next 60 days), by = begin | deadline,
              include_undated, include_past_unfinished (unfinished tasks dated before the window),
              status = todo | completed,
              order = date (default; undated last) | priority | completion (latest completed first)
    EVENT     start, end (default today), match = starting | spanning; by date and time
    REMINDER  include_finished, tag; open first, then by date and time, undated last
    RECORD    start*, end*, tag, order = date (default, oldest first) | newest

Report parameters:
    AGENDA            start*, end*          tasks and events, by date and time
    DAILY_AGENDA      start*, end*          one DayAgenda per day; events appear on every day they run
    WEEKLY_SUMMARY    reference_date (default today)
    MONTHLY_OVERVIEW  year*, month*
    TAGS              kind (an item kind; default all kinds)
    UNITS             (none)                record units with use counts, most used first

Confirmation: a service built with confirmations on holds sensitive calls instead of running them
(deleting an item, renaming a tag into an existing tag, editing a shared field of a recurring item).
Such a call raises ConfirmationRequired (procday.domain.errors) with a question for the user and a
token; nothing has changed yet. Call `confirm(token)` to run it; to decline, do nothing.

Finished means status completed or missed (procday.domain.item.FINISHED_STATUSES).
For day counts, overdue flags, and finished flags on every returned item, wrap the service in
procday.service.timing.TimedService.

Listing tasks or events, and the agendas, first store any recurring occurrences the window calls for.
Their date window is at most 366 days (days at most 365). Deleting an occurrence of a recurring task
or event marks it cancelled instead, so the series does not recreate it; cancelled items are hidden
from get, list, update, and reports. Moving a recurring occurrence to another date returns a new
item (new id) in the series and cancels the original, so its date is not recreated. A recurring item needs its date (target_date / begin_date),
which becomes the series anchor.
"""

from abc import ABC, abstractmethod
from datetime import date
from typing import Any, List, Optional

from procday.domain.kinds import ItemKind
from procday.domain.user import User
from procday.service.topics import ReportKind


class ServiceInterface(ABC):
    # The user.
    @abstractmethod
    def user(self) -> Optional[User]:
        """The app's user, or None before first-launch setup."""
        raise NotImplementedError

    @abstractmethod
    def today(self) -> date:
        """The service's current date; every "today" default is measured from it."""
        raise NotImplementedError

    @abstractmethod
    def set_up_user(self, name: str, email: Optional[str] = None, address: Optional[str] = None) -> User:
        """Create the app's user on first launch; raises ConflictError if it already exists."""
        raise NotImplementedError

    # Items.
    @abstractmethod
    def get[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        """The item of this kind with this id; raises NotFoundError otherwise."""
        raise NotImplementedError

    @abstractmethod
    def list[T](self, kind: ItemKind[T], /, **filters: Any) -> List[T]:
        raise NotImplementedError

    @abstractmethod
    def create[T](self, kind: ItemKind[T], /, **fields: Any) -> T:
        raise NotImplementedError

    @abstractmethod
    def update[T](self, kind: ItemKind[T], item_id: int, /, **changes: Any) -> T:
        """Partial update. Completing a recurring task or finishing an event creates its next occurrence;
        shared fields (title, description, tags, and priority or location/link) apply to the whole series."""
        raise NotImplementedError

    @abstractmethod
    def delete[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        raise NotImplementedError

    # Reports and tags.
    @abstractmethod
    def report[T](self, topic: ReportKind[T], /, **params: Any) -> T:
        raise NotImplementedError

    @abstractmethod
    def rename_tag(self, old_name: str, new_name: str) -> int:
        """Rename a tag on every item of every kind; returns how many items carried it."""
        raise NotImplementedError

    # Confirmation.
    @abstractmethod
    def confirm(self, token: str) -> Any:
        """Run the request held under the token of a ConfirmationRequired and return what that call
        would have returned. A token works once and expires; otherwise raises NotFoundError."""
        raise NotImplementedError
