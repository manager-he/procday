
# Test layers

tests
    - unit
        - datamodel
        - db
        - item service
        - recurrence
        - reminder and record service
        - user service
    - integration
        - console
        - console reminders and records


# Test coverage

## Unit tests

### Datamodel (`test_datamodel.py`)

Common:
 - Table creation and inspection
 - Inserting items, items with recurrence and tags
 - Full user workflow through a Session
 - Reminder is an Item subclass with optional date, and can be finished with date and time
 - Recorder stores value, unit, date and tags, and sums monthly totals by tag
 - Recorder `record_class` defaults to "daily record"

Rare:
 - Recorder rejects a missing value or unit

### Database repositories (`test_db.py`, `test_db_reminder_recorder.py`)

Common:
 - User, task, event and recurrence repository CRUD
 - Task `completed_at` round trip
 - Item search by deadline and by begin datetime
 - Recurrence id and linked item ids
 - Reminder and recorder round trip, including status update
 - Recorder keeps Decimal values and default class
 - `list_by_type` separates reminders and recorders
 - Same tag name is allowed for different users

Rare:
 - Missing ids return None
 - Mismatched subtype is rejected
 - Missing required title is rejected
 - Wrong date type is rejected
 - Invalid frequency on readback raises
 - In-memory user repository lists all ids

### Service package (`tests/unit/service/`)

One module per service area. The shared `service` fixture (in-memory SQLite) lives in `tests/conftest.py`.

- `test_tasks.py`: task create defaults, complete and reopen, update, listing starting today or due today, sorted by priority. Pure: `order_tasks`, `with_completion`.
- `test_events.py`: event create keeps link and location, lists events spanning today, unknown status and invalid recurrence rejected. Pure: `spans`.
- `test_series.py`: recurrence validation, recurring task and event occurrences, completing creates the next occurrence, shared fields update the whole series, `max_occurrences`, reversed range rejected. Pure: `anchor_of`, `template_of`, `copy_on`, `occurrences_to_create`, `is_finished`.
- `test_summary.py`: weekly summary and monthly recorder overview. Pure: `build_weekly_summary`, `build_recorder_overview`.
- `test_validation.py`: pure input rules and tag normalization.
- `test_service_behavior.py`: characterization tests locking the behavior of the service facade.

### Recurrence (`test_recurrence.py`)

Common:
 - Weekly occurrences within a window
 - Interval skips periods
 - Next date after a given date skips past dates

Rare:
 - No occurrence before anchor date
 - `end_date` stops expansion
 - `max_occurrences` counts from anchor
 - Monthly rule clamps to last day of month
 - Yearly leap day clamps in a non-leap year
 - Invalid rule is rejected

- `test_reminders.py`: reminder without date can be finished and reopened, listing filtered by normalized tag, reminders do not appear as tasks, reminder time requires a date, updating a reminder rejects status changes.
- `test_records.py`: record defaults to today and daily class, listing by date range and tag, record rejects bad value and unit, updating a record rejects unknown fields, listing and renaming tags with counts.

### User service (`test_user_service.py`)

Common:
 - Create user

## Integration tests

### Console (`test_console.py`)

End-to-end through `Console` with scripted input and the real `Service` on SQLite:
 - Quit prints goodbye
 - Viewing users lists seeded users
 - Unknown menu option reprompts
 - Add task then list shows it
 - Add task rejects empty title, and invalid deadline reprompts until valid
 - Complete task marks it completed, and reports a missing id
 - Add event then list today shows it, and list today with no events

### Console reminders and records (`test_console_reminders_records.py`)

End-to-end through `Console` with scripted input and the real `Service` on SQLite:
 - Add reminder, list, finish, and see it completed
 - Add record retries a bad number, then shows the monthly overview by unit and tag
 - Add record with an empty unit prints the error and returns to the menu
