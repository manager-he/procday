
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

### Item service (`test_item_service.py`)

Common:
 - Task create defaults, complete and reopen, update keeps unchanged fields
 - Listing tasks starting today or due today, sorted by priority
 - Event create keeps link and location, lists events spanning today
 - Recurring task and event expand into occurrences
 - Completing a recurring task creates the next occurrence
 - Shared fields update the whole series
 - Weekly summary of completed and unfinished tasks

Rare:
 - Empty title and unknown status are rejected
 - Unknown event status is rejected
 - Invalid recurrence frequency or rule is rejected
 - Finished event creates next occurrence only within `max_occurrences`
 - Undated items and out-of-window items are skipped in occurrence listing
 - Reversed date range is rejected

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

### Reminder and record service (`test_reminder_record_service.py`)

Common:
 - Reminder without date can be finished and reopened
 - Listing reminders filtered by normalized tag
 - Reminders do not appear as tasks
 - Record defaults to today and daily class
 - Listing records by date range and tag
 - Monthly overview totals by unit and by tag
 - Listing and renaming tags with counts

Rare:
 - Reminder time requires a date
 - Updating a reminder rejects status changes
 - Record rejects bad value and unit
 - Updating a record rejects unknown fields
 - Rename returns the number of records changed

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
