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
* **[Recurrence](src/procday/domain/recurrence.py)**: Repetition rule defining recurring items by `frequency`, `interval`, `end_date`, and `max_occurrences`.
* **[RecurrenceRule](src/procday/domain/recurrence.py)**: Input shape for `frequency`, `interval`, `end_date`, and `max_occurrences` when creating a task or event with recurrence.
* **[WeeklySummary](src/procday/domain/summary.py)**: Week range with completed and unfinished task lists and their counts.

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

* `create(item: Task | Event) -> Optional[Task | Event]`: Persist a task or event item.
* `update(item: Task | Event) -> Optional[Task | Event]`: Update an existing task or event.
* `delete(item_id: int) -> Optional[Task | Event]`: Remove an item by ID.
* `get(item_id: int) -> Optional[Task | Event]`: Retrieve an item by ID.
* `search(user_id: int, *, start_datetime: datetime, end_datetime: datetime, date_field: Literal["begin", "deadline"] = "begin") -> List[Task | Event]`: Find items whose `begin` (start) or `deadline` (end) falls within the date-time window. A deadline without a time matches on date only.
* `list_by_user(user_id: int) -> List[Task | Event]`: Retrieve all tasks and events owned by a user.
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

Implemented in [service](src/procday/service/service.py). Validation failures raise `ValueError`.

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

## Open Design Gaps

* **max_occurrences**: Honoured by the service rules, but the story lists only frequency, interval, and end date. Decide whether to keep it in the user story.
