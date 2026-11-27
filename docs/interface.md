# Overview

Procday maintains a layered architecture with three main interface layers:

* [Console presentation](../src/procday/presentation/console/): Interactive menus, typed prompts, views, and feature workflows. It depends only on the service interface and domain types.
* [Domain](src/procday/domain): Shared entity data interfaces transferred across layers.
* [Persistence](src/procday/persistence/interface.py): Abstract repository interfaces for data access and storage operations.
    * [Repository Factory](src/procday/persistence/factory.py): Factory interface to configure and instantiate concrete repository implementations (database and in-memory).
* [Service](src/procday/service/service.py): Business logic interface coordinating domain entities and repositories.

---

# Domain Layer

Defines core data structures shared across layers:

* **[User](src/procday/domain/user.py)**: Represents user identity with attributes `id`, `name`, `email`, and `address`.
* **[Task](src/procday/domain/item.py)**: Actionable item with `title`, `user_id`, `description`, `status`, `tags`, `priority`, target start date/time, deadline date/time, `completed_at`, and optional `recurrence_id`.
* **[Event](src/procday/domain/item.py)**: Time-bound calendar event with `title`, `user_id`, `description`, `status`, `tags`, begin date/time, end date/time, `location`, `link`, and optional `recurrence_id`.
* **[Reminder](src/procday/domain/item.py)**: Quick note with `title`, `user_id`, `description`, optional `begin_date` and `begin_time`, `status` (todo or completed), and `tags`.
* **[Recorder](src/procday/domain/item.py)**: Record of a past occurrence with `title`, `user_id`, `description`, `value` (`Decimal`), `unit`, record date `begin_date`, `record_class` (default `daily record`), and `tags`.
* **[Recurrence](src/procday/domain/recurrence.py)**: A stored series: `id`, `user_id`, and its `rule`.
* **[ItemKind](src/procday/domain/kinds.py)**: Typed key for one item kind (`TASK`, `EVENT`, `REMINDER`, `RECORD`); passing it to the service decides the result type.
* **[RecurrenceRule](src/procday/domain/recurrence.py)**: Frozen data: `frequency` (one of `RECURRENCE_FREQUENCIES`), `interval`, `end_date`, and `max_occurrences`. The request builder checks it; [series](src/procday/service/handlers/series.py) computes its dates.
* **Item vocabulary** in [item](src/procday/domain/item.py): `TASK_STATUSES`, `EVENT_STATUSES`, `REMINDER_STATUSES`, `UNFINISHED_STATUSES`, `DEFAULT_PRIORITY`, `RECORD_CLASS_DEFAULT`.
* **[WeeklySummary](src/procday/domain/summary.py)**: Week range with completed and unfinished task lists and their counts.
* **[RecorderOverview](src/procday/domain/summary.py)**: Month with `month_start`, `record_count`, `totals_by_unit`, and `tag_totals` (tag, unit, total, count).

---

# Persistence Layer

Contracts in [persistence interface](src/procday/persistence/interface.py). The service layer imports only this module; the SQLAlchemy implementations live in [db](src/procday/persistence/db.py). Write methods return the stored object or raise a `ProcdayError`.

## ItemQuery

`ItemQuery[T]` is a frozen query object: one item kind, one user (both required), and optional conditions that must all hold (AND only):

* `start`, `end`: inclusive date window, tested against the `on` date (`"begin"`, or `"end"` = a task's deadline).
* `match`: `"within"` (the `on` date is in the window) or `"overlaps"` (the begin-to-end span overlaps it).
* `dated`: `True` / `False` for items with / without the `on` date.
* `recurrence_id`, `recurring`: series lookups (tasks and events only).
* `statuses`, `tag`, `completed_between` (tasks only).

Inconsistent combinations (half a window, a reversed window, `overlaps` without a window, recurrence on a record) raise `InvalidInputError` when the query is built.

## ItemRepository

* `get(item_id, kind) -> Optional[T]`: The item when it exists and is of that kind.
* `find(query: ItemQuery[T]) -> List[T]`: Items matching the query, ordered by id; filtering runs in SQL.
* `create(item) -> T`, `update(item) -> T`: The kind comes from the item's class. Updating an id that belongs to another kind raises `NotFoundError`.
* `delete(item_id, kind) -> T`: Remove and return the item; `NotFoundError` when it is missing or of another kind.

## TagRepository

* `counts(user_id, kind=None) -> List[Tuple[str, int]]`: Tags in use with their item counts, optionally for one kind, most used first.
* `rename(user_id, old, new) -> int`: Rename the user's tag on every item of every kind. When `new` already exists, items move to it (no duplicates) and the old tag is deleted. Returns how many items carried the old tag.

## UserRepository and RecurrenceRepository

* Users: `create(user)` (a user without an id is given one), `get(user_id)`, `first()` (the earliest user: the profile of a single-user install).
* Recurrences: `create(recurrence)`, `get(recurrence_id)`.

## UnitOfWork and PersistenceFactory

`UnitOfWork` is a protocol exposing `users`, `items`, `tags`, and `recurrences`; used as a context manager it commits on success and rolls back on error. `DBUnitOfWork` and `InMemoryUnitOfWork` (users only) satisfy it.

[PersistenceFactory](src/procday/persistence/factory.py) satisfies `UnitOfWorkFactory`:

* `config_db(url, clean_mode, echo)`: Configure the database connection and create the schema.
* `create_unit_of_work(from_db=True) -> UnitOfWork`.

---

# Service Layer

Entry point [Service](src/procday/service/service.py), implementing [ServiceInterface](src/procday/service/interface.py). Validation failures raise `InvalidInputError` (a `ValueError`); missing items raise `NotFoundError`.

The app is **single-user**. On start the console calls `user()`; on first launch (no user yet) it asks for a name and calls `set_up_user(name)`. Every other call acts for that user, so no call takes a user id. Storage still records `user_id` on every row and the handlers only return the user's own items, so the database can hold more users later.

Every call is about a typed **topic**, and the topic decides the result type:

* Item kinds from [kinds](src/procday/domain/kinds.py): `TASK`, `EVENT`, `REMINDER`, `RECORD` (`get(TASK, 5)` is a `Task`).
* Report topics from [topics](src/procday/service/topics.py): `AGENDA`, `DAILY_AGENDA`, `WEEKLY_SUMMARY`, `MONTHLY_OVERVIEW`, `TAGS`, `UNITS`.

The console composition root is `src/procday/main.py`. The presentation package depends on `ServiceInterface` and does not import persistence or database modules. Normal mode uses a persistent SQLite file (`~/.procday/procday.db` by default); `--dev` uses isolated in-memory SQLite, a "Dev user" profile, and service-seeded sample data.

## How a call runs

1. `Service` asks `ServiceContext` for the user's id, opens one unit of work for the whole call, and passes the call to `RequestDirector` ([requests](src/procday/service/requests.py)).
2. The director rejects any name the (topic, action) pair does not accept (and any action the topic does not support), then runs one `RequestBuilder.set_*` step per name. Each step normalizes and checks its own value: non-empty title and unit, finite `Decimal` value, status from the kind's list, list choices (`by`, `order`, `match`), `days` of at least 0, tags trimmed and lowercased (30 characters at most), record class defaulted.
3. `RequestBuilder.build()` checks the required parts (an item id when the action targets one item, required values) and returns a frozen `Request`.
4. `Service` hands the request to the topic's handler in [handlers](src/procday/service/handlers/):
   * [ItemHandler](src/procday/service/handlers/base.py) subclasses per item kind: [TaskHandler](src/procday/service/handlers/tasks.py), [EventHandler](src/procday/service/handlers/events.py), [ReminderHandler](src/procday/service/handlers/reminders.py), [RecordHandler](src/procday/service/handlers/records.py). The base fixes the steps (load the user's item, apply, check item, store, after-update hook); subclasses fill in the hooks and their own listing. Handlers only enforce rules that span fields or need stored data, such as a reminder time needing a date or a record date that cannot be cleared.
   * [ReportHandler](src/procday/service/handlers/base.py) subclasses ([reports](src/procday/service/handlers/reports.py)): `WeeklySummaryHandler`, `UnitsHandler`, and the `CompositeHandler`s `AgendaHandler` (a task list plus an event list), `DailyAgendaHandler` (a task list plus a spanning event list, split into days) and `MonthlyOverviewHandler` (a record list, summed). A composite splits its request into child requests, runs them with the child item handlers, and combines the results.
   * `TagHandler`: tag counts (report) and tag rename (update).
5. With confirmations on, `Service` asks the handler's `confirmation(request, uow)` hook before step 4; see [Confirmation](#confirmation-confirm-01).

## Item operations

* `get(kind, item_id) -> T`
* `list(kind, **filters) -> List[T]`
* `create(kind, **fields) -> T`
* `update(kind, item_id, **changes) -> T`: Partial; a field left out keeps its value, a field passed as `None` is cleared.
* `delete(kind, item_id) -> T`

Accepted names (`*` = required on create):

| Kind | Create / update fields | List filters |
|---|---|---|
| TASK | title\*, description, target_date, target_time, ddl_date, ddl_time, tags, priority (default 4), recurrence (create only), status (update only: todo, completed) | start, end or days (from today; default today and the next 60 days), by = begin or deadline, include_undated, include_past_unfinished, status = todo or completed, order = date, priority, or completion |
| EVENT | title\*, description, begin_date, begin_time, end_date, end_time, tags, location, link, recurrence (create only), status (update only: todo, in progress, completed, missed) | start, end (default today), match = starting or spanning |
| REMINDER | title\*, description, begin_date, begin_time (needs a date), tags, status (update only: todo, completed) | include_finished, tag |
| RECORD | title\*, value\* (finite `Decimal`), unit\*, description, record_date (default today), record_class (default `daily record`), tags | start\*, end\*, tag, order = date or newest |

Anything else, including `id`, `user_id`, `recurrence_id`, and `completed_at`, raises `InvalidInputError`. For tasks, `completed_at` follows the status: set when it becomes completed, cleared otherwise.

## Reports and tags (Statistics 01, Recorder 03-04)

`report(topic, **params) -> T`:

* `report(AGENDA, start=, end=) -> List[Task | Event]`: Tasks and events dated within the inclusive range, sorted by date, then time of day (untimed first), then id.
* `report(DAILY_AGENDA, start=, end=) -> List[DayAgenda]`: One entry per day of the range with its tasks (on their target date) and the events running that day (multi-day events appear on each day), in agenda order.
* `report(WEEKLY_SUMMARY, reference_date=today) -> WeeklySummary`: Tasks completed this week, and unfinished tasks starting or due this week (Monday to Sunday).
* `report(MONTHLY_OVERVIEW, year=, month=) -> RecorderOverview`: Record count, totals per unit, and per-tag totals per unit for one calendar month. Untagged records use an empty tag name.
* `report(TAGS, kind=None) -> List[Tuple[str, int]]`: Tags with item counts, optionally for one kind, most used first.
* `report(UNITS) -> List[Tuple[str, int]]`: Record units with record counts, most used first.

## Timing decorators

[timing](src/procday/service/timing.py) adds "days from today" without changing items or the service:

* `Timed(item, today)` decorates one item. Every item attribute reads through unchanged, and it adds `days_to_start` (task target date, event/reminder begin date, record date), `days_to_end` (task deadline, event end date), `finished` (status in `FINISHED_STATUSES`: completed or missed; records count as finished), `overdue` (unfinished and its end date, or else start date, is before today), and `item_kind`. Day counts are negative in the past and 0 today.
* `TimedService(service)` decorates a service: the same `ServiceInterface` calls, with every item in a result, including items inside reports, returned as `Timed`, measured from `service.today()`. The web API uses it; the console uses the plain service.

`rename_tag(old_name, new_name) -> int`: Rename a tag on every item of every kind (tags are shared across kinds); merges into `new_name` if it exists. Returns how many items carried the tag.

## Recurrence (Recurrence 01, Event 01)

* A task or event created with `recurrence=RecurrenceRule(...)` stores the rule and links to it. Frequency is daily, weekly, monthly, or yearly; interval must be at least 1.
* Listing tasks or events, and the agenda, first store the missing occurrences of the user's series in the window (they are real rows so they can be completed or edited). This is the one write step inside a read.
* [Series](src/procday/service/handlers/series.py) does this work inside the caller's unit of work and is shared by the task and event handlers. The same module holds the rule date math (`rule_dates`, `dates_between`, `next_date_after`: counting starts at the anchor date; monthly and yearly steps clamp to the month's last day) and the series helpers (`anchor_of`, `is_finished`, `template_of`, `copy_on`).
* Next occurrence: when a recurring task becomes completed, or a recurring event becomes completed or missed, the next occurrence after it is created if the rule allows one.
* Series edits: updating shared fields applies them to every item in the series. Shared task fields are title, description, priority, and tags; shared event fields are title, description, tags, location, and link. Dates and status stay per item.

## Confirmation (Confirm 01)

`Service(..., confirmations=True)` (and `build_service(confirmations=True)`) turns it on; it is off by default. The console turns it on; the web app does not yet.

* Sensitive requests: deleting any item; renaming a tag into an existing tag (merge); updating a shared field of a recurring task or event to a new value (empty values `None`, `""`, `[]` count as equal).
* Each handler decides through `Handler.confirmation(request, uow) -> Optional[str]` (default `None`). `ItemHandler` asks on delete and calls `_update_question` on update; tasks and events use `Series.edit_question`; `TagHandler` asks on a merge. The hook only reads.
* A sensitive call raises `ConfirmationRequired(token, message)` (in [errors](src/procday/domain/errors.py)) and changes nothing. [Confirmations](src/procday/service/confirmation.py) holds the built request for 5 minutes.
* `confirm(token) -> Any`: run the held request and return what the original call would have returned. A token works once; an unknown or expired token raises `NotFoundError`. To decline, do nothing.

## User (User 01)

* `user() -> Optional[User]`: The app's user, or `None` before first-launch setup.
* `set_up_user(name, email=None, address=None) -> User`: Create the app's user; raises `ConflictError` if it exists. Any other call before setup raises `NotFoundError`.

## Open Design Gaps

* **max_occurrences**: Honoured by the service rules, but the story lists only frequency, interval, and end date. Decide whether to keep it in the user story.
* **Reminder recurrence**: the `item` table stores `recurrence_id` for every item type, so the database accepts a recurrence on a reminder. Decide whether the service rejects it, since the user story excludes recurrence, or whether the column moves off `Item`.
* **Mixed units**: a tag can hold records in different units (for example USD and minutes), and the overview shows one total per unit. Decide whether a tag should be locked to a single unit.
