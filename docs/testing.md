# Testing

Run the complete test suite with:

```sh
uv run pytest
```

## Unit Tests

- `tests/unit/test_datamodel.py`, `test_db.py`, and `test_db_reminder_recorder.py` cover SQLAlchemy models and repository behavior.
- `tests/unit/service/` covers the service facade, request building and field whitelists (`test_requests.py`), the builder's value checks (`test_validation.py`), each item kind, recurring series, summaries, and query behavior. `tests/unit/test_recurrence.py` covers the rule date math; `test_handlers.py` covers composite handlers and one unit of work per call. `test_listing_order.py` covers the orders and filters the service owns (agenda by time, daily agenda, task status and completion order, reminder and record order, units), and `test_timing.py` covers the `Timed` and `TimedService` decorators.
- `tests/unit/test_service_getters.py` covers typed service reads, including missing IDs and type mismatches.
- `tests/unit/test_user_service.py` and `tests/unit/service/test_service_behavior.py` cover single-user setup and that items stored for another user stay invisible.
- `tests/unit/test_console_prompts.py` covers typed input validation, defaults, clearing optional values, and cancellation.
- `tests/unit/test_console_views.py` covers presentation formatting and empty states.
- `tests/unit/test_presentation_layering.py` checks that the presentation package does not import persistence or database modules, and that the service package imports only the persistence interfaces.

## Integration Tests

`tests/integration/test_console_app.py` runs scripted user input through the real console and SQLite-backed service. It covers task creation/completion, record creation and summaries, dev sample data, and persistence when a file-backed database is reopened by a new service instance. `tests/integration/console/test_navigation.py` covers the first-launch name prompt.

The console tests inject input and output functions, so the interactive loop is testable without a terminal, sleeps, or a live database server.
