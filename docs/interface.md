# Overview

Procday maintains a layered architecture with three main interface layers:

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
* **[Recurrence](src/procday/domain/recurrence.py)**: Repetition rule defining recurring items by `frequency`, `interval`, `end_date`, and `max_occurrences`.
* **[RecurrenceRule](src/procday/domain/recurrence.py)**: Input shape for `frequency`, `interval`, `end_date`, and `max_occurrences` when creating a task or event with recurrence.
* **[WeeklySummary](src/procday/domain/summary.py)**: Week range with completed and unfinished task lists and their counts.
* **[RecorderOverview](src/procday/domain/summary.py)**: Month with `month_start`, `record_count`, `totals_by_unit`, and `tag_totals` (tag, unit, total, count).

---

# Persistence Layer

Abstract repository interfaces in [persistence interface](src/procday/persistence/interface.py) decoupled from storage backends:

## UserRepository

* `create(user: User) -> Optional[User]`: Persist a new user.
* `update(user: User) -> Optional[User]`: Update existing user attributes.
* `delete(user_id: int) -> Optional[User]`: Remove a user by ID.
* `get(user_id: int) -> Optional[User]`: Retrieve a user by ID.
* `list_all_ids() -> List[int]`: Return all stored user IDs.

## ItemRepository

Item types `Task | Event | Reminder | Recorder` share the signatures below.

* `create(item: Task | Event) -> Optional[Task | Event]`: Persist a task or event item.
* `update(item: Task | Event) -> Optional[Task | Event]`: Update an existing task or event.
* `delete(item_id: int) -> Optional[Task | Event]`: Remove an item by ID.
* `get(item_id: int) -> Optional[Task | Event]`: Retrieve an item by ID.
* `search(user_id: int, *, start_datetime: datetime, end_datetime: datetime, date_field: Literal["begin", "deadline"] = "begin") -> List[Task | Event]`: Find items whose `begin` (start) or `deadline` (end) falls within the date-time window. A deadline without a time matches on date only.
* `list_by_user(user_id: int) -> List[Task | Event | Reminder | Recorder]`: Retrieve all items owned by a user.
* `list_by_type(user_id: int, item_type: Literal["reminder", "recorder"]) -> List[Reminder | Recorder]`: Retrieve all items of one type owned by a user.
* `get_recurrence_id(item_id: int) -> Optional[int]`: Retrieve the associated recurrence pattern ID for an item.

## RecurrenceRepository

* `create(recurrence: Recurrence) -> Optional[Recurrence]`: Persist a new recurrence schedule.
* `update(recurrence: Recurrence) -> Optional[Recurrence]`: Update recurrence rule parameters.
* `delete(recurrence_id: int) -> Optional[Recurrence]`: Remove a recurrence rule by ID.
* `get(recurrence_id: int) -> Optional[Recurrence]`: Retrieve a recurrence rule by ID.
* `get_item_ids(recurrence_id: int) -> List[int]`: Retrieve all item IDs associated with a recurrence rule.

## PersistenceFactory

Defined in [persistence factory](src/procday/persistence/factory.py):

* `config_db(url, clean_mode, echo)`: Configure the underlying database connection and initialize schema.
* `create_user_repo(from_db=True)`: Instantiate a user repository (database or in-memory).
* `create_item_repo(from_db=True)`: Instantiate an item repository.
* `create_recurrence_repo(from_db=True)`: Instantiate a recurrence repository.

---

# Service Layer

Business logic entry point in [service](src/procday/service/service.py) ([service interface](src/procday/service/interface.py)):

* `create_user(name, uid, email, address) -> User`: Create and persist a user profile.
* `get_user_names(user_ids: List[int]) -> List[str]`: Retrieve formatted user identifiers and names for a list of user IDs.

## Service Methods (Task, Event, Recurrence, Statistics)

[Service](src/procday/service/service.py) is a facade that delegates each call to the module owning it: [tasks](src/procday/service/tasks.py), [events](src/procday/service/events.py), [reminders](src/procday/service/reminders.py), [records](src/procday/service/records.py), [summary](src/procday/service/summary.py), [series](src/procday/service/series.py), and [users](src/procday/service/users.py). Shared validation lives in [validation](src/procday/service/validation.py). Validation failures raise `ValueError`.

### Identity (User 01)

* First-launch prompt and local env file storage belong to the presentation layer; the service only needs `create_user`.

### Task (Task 01-04)

* `create_task(user_id, title, *, description, target_date, target_time, ddl_date, ddl_time, tags, priority=4, recurrence) -> Task`: Reject empty title; status starts as todo. `recurrence` is an optional `RecurrenceRule`, stored as a recurrence and linked to the task.
* `update_task(task_id, **fields) -> Task`: Partial update; reject empty title or unknown status. `completed_at` is set when status becomes completed and cleared otherwise.
* `complete_task(task_id) -> Task` and `reopen_task(task_id) -> Task`: Change status to completed or todo.
* `list_tasks_starting(user_id, days, *, by_priority=False) -> List[Task]`: Tasks starting today through the next n days, then undated tasks. Lower priority number sorts first.
* `list_tasks_due_today(user_id) -> List[Task]`: Tasks whose deadline is today, sorted by priority.

### Event (Event 01-04)

* `create_event(user_id, title, *, description, begin_date, begin_time, end_date, end_time, tags, location, link, recurrence) -> Event`: Reject empty title; status starts as todo. `recurrence` is an optional `RecurrenceRule`, stored as a recurrence and linked to the event.
* `update_event(event_id, **fields) -> Event`: Partial update; reject empty title or unknown status.
* `set_event_status(event_id, status) -> Event`: Status is one of todo, in progress, completed, missed.
* `list_events_today(user_id) -> List[Event]`: Events that start or span today, sorted by begin time.

### Recurrence (Recurrence 01, Event 01)

* `create_recurrence(user_id, frequency, interval=1, end_date=None) -> Recurrence`: Frequency is daily, weekly, monthly, or yearly; interval must be at least 1.
* `list_occurrences(user_id, start_date, end_date) -> List[Task | Event]`: Tasks and events dated within the range, inclusive, sorted by (date, id). Missing occurrences of recurring series in the range are created first (auto-create on query), so a query for the next month returns the stored schedule. Undated items are skipped. Reversed ranges raise `ValueError`.
* Schedule rules live in [service recurrence](src/procday/service/recurrence.py), not the domain: `iter_dates(rule, anchor)`, `expand_dates(rule, anchor, start, end)`, and `next_date_after(rule, anchor, after)`. Counting starts at the anchor date by interval and honours `end_date` and `max_occurrences`. Monthly and yearly rules clamp to the last valid day of the month. Invalid rules (unknown frequency, interval below 1) raise `ValueError`.
* Next occurrence: when a recurring task becomes completed, or a recurring event becomes completed or missed, the service creates the next occurrence after it, if the rule allows one.
* Series edits: `update_task` and `update_event` apply shared fields to every item in the series. Shared task fields are title, description, priority, and tags. Shared event fields are title, description, tags, location, and link. Dates and status stay per item.

### Statistics (Statistics 01)

* `weekly_summary(user_id, reference_date) -> WeeklySummary`: Completed tasks finished this week and unfinished tasks with a target or deadline this week (Monday to Sunday).
* `monthly_recorder_overview(user_id, year, month) -> RecorderOverview`: Record count, totals per unit, and per-tag totals per unit sorted by total value for one calendar month. Untagged records use an empty tag name. The caller passes last month explicitly for the "last month" default.

### Reminder (Reminder 01-04)

* `create_reminder(user_id, title, *, description=None, begin_date=None, begin_time=None, tags=None) -> Reminder`: Reject empty title; status starts as todo. Date and time are optional.
* `update_reminder(reminder_id, **fields) -> Reminder`: Partial update of title, description, begin date and time, and tags; reject empty title. Status changes only through finish and reopen.
* `finish_reminder(reminder_id) -> Reminder` and `reopen_reminder(reminder_id) -> Reminder`: Change status to completed or todo.
* `delete_reminder(reminder_id) -> Reminder`: Remove a reminder and return it.
* `list_reminders(user_id, *, include_finished=False, tag=None) -> List[Reminder]`: Unfinished reminders by default, with an optional tag filter.

### Recorder (Recorder 01-04)

* `create_record(user_id, title, value, unit, *, description=None, record_date=None, record_class=None, tags=None) -> Recorder`: Reject empty title or unit and a value that is not a finite `Decimal`. `record_date` defaults to today and `record_class` to `daily record`. Tags are trimmed and lowercased.
* `update_record(record_id, **fields) -> Recorder`: Partial update of title, value, unit, record date, description, and tags; reject the same invalid inputs as create.
* `delete_record(record_id) -> Recorder`: Remove a record and return it.
* `list_records(user_id, start_date, end_date, *, tag=None) -> List[Recorder]`: Records dated within the range, inclusive, sorted by (date, id), with an optional tag filter.
* `list_tags(user_id) -> List[Tuple[str, int]]`: Tags used by the user's records with usage counts, sorted by count descending.
* `rename_tag(user_id, old_name, new_name) -> int`: Rename the user's tag and return the number of records changed. Tags belong to a user, so `name` is unique per user. If the user already has `new_name`, relink the records to that tag and delete the old one. Records that already have the new tag keep only one copy.

## Open Design Gaps

## Open Design Gaps

* **max_occurrences**: Honoured by the service rules, but the story lists only frequency, interval, and end date. Decide whether to keep it in the user story.
* **Reminder recurrence**: the `item` table stores `recurrence_id` for every item type, so the database accepts a recurrence on a reminder. Decide whether the service rejects it, since the user story excludes recurrence, or whether the column moves off `Item`.
* **Mixed units**: a tag can hold records in different units (for example USD and minutes), and the overview shows one total per unit. Decide whether a tag should be locked to a single unit.
