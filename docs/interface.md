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
* **[Event](src/procday/domain/item.py)**: Time-bound calendar event with `title`, `user_id`, `description`, `status`, `tags`, begin date/time, end date/time, `location`, and optional `recurrence_id`.
* **[Recurrence](src/procday/domain/recurrence.py)**: Repetition rule defining recurring items by `frequency`, `interval`, `end_date`, and `max_occurrences`.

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

## Planned Service Methods

Not yet implemented. Gaps against [user stories](docs/userStory.md) are listed under each group.

### Identity (User 01)

* First-launch prompt and local env file storage belong to the presentation layer; the service only needs `create_user`.

### Task (Task 01-04)

* `create_task(user_id, title, *, description, target_date, target_time, ddl_date, ddl_time, tags, priority, recurrence_id) -> Task`: Reject empty title; default priority to medium and status to todo.
* `update_task(task_id, **fields) -> Task`: Partial update; reject empty title.
* `complete_task(task_id) -> Task` and `reopen_task(task_id) -> Task`: Change status and record completion time.
* `list_tasks_starting(user_id, days: int) -> List[Task]`: Tasks with target date in today through the next n days; undated tasks last.
* `list_tasks_due_today(user_id) -> List[Task]`: Tasks whose deadline is today.
* `sort` option on task lists by priority.

### Event (Event 01-04)

* `create_event(user_id, title, *, description, begin_date, begin_time, end_date, end_time, tags, location, link, recurrence_id) -> Event`: Reject empty title.
* `update_event(event_id, **fields) -> Event`: Partial update; reject empty title.
* `set_event_status(event_id, status) -> Event`: Status is one of todo, in progress, completed, missed.
* `list_events_today(user_id) -> List[Event]`: Events that start or span today.

### Recurrence (Recurrence 01)

* `create_recurrence(user_id, frequency, interval, end_date) -> Recurrence`: Frequency is daily, weekly, monthly, or yearly.
* `update_occurrence(item_id, **fields)` and `update_remaining_schedule(item_id, **fields)`: Edit one occurrence or the rest of the series without altering history.

### Statistics (Statistics 01)

* `weekly_summary(user_id, reference_date) -> WeeklySummary`: Completed and unfinished task counts and lists for the week containing the reference date.

## Open Design Gaps

These need developer decisions before implementation. Changes are additive, but some touch the domain and persistence layers.

* **Persistence queries**: `ItemRepository.search` filters only by begin datetime. Deadline lookup (Task 04) and event overlap with today (Event 04) need new query methods.
* **Missing fields**: `Task` has no completion timestamp; `Event` has no `link` field (the schema has `event_url`).
* **Status and priority values**: Task statuses and priority levels are not defined. The domain default priority is `4`, while the story says medium.
* **Occurrence overrides**: Editing a single occurrence without changing history needs an exception record. No schema exists for it.
* **Empty service interface**: [service/interface.py](src/procday/service/interface.py) is empty, so the planned methods have no abstract contract yet.