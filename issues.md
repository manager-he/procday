# Issues

Each entry found by a test names that test. Known-issue tests are strict xfails (see [docs/testing.md](docs/testing.md#known-issue-tests)): when a fix makes one pass, remove its marker and this entry together.

Severity: **High** can lose or expose data without the user's doing; **Medium** lets bad input crash a call or corrupt stored data; **Low** is hardening or a narrow edge.

## Web app has no assistant yet

The assistant (Assistant 01-04) is in the console only. To add it: `POST /api/assistant/messages {message, conversation_id?}` and `POST /api/assistant/confirmations {conversation_id, token, approve}` returning `AgentReply`, plus `DELETE /api/assistant/conversations/{id}`; build the assistant in `server.py` with `build_assistant`. It needs confirmations on, so fix the issue below first. `Assistant` is not thread-safe, and FastAPI runs sync endpoints on a thread pool, so guard it with a lock.

## Web app does not use Confirm 01 yet

The web app builds its service with confirmations off, so its sensitive calls run without the service asking. The default frontend still hard-codes its own delete confirmation, and series-wide edits and tag merges run without a question. To fix: map `ConfirmationRequired` to an HTTP response carrying the token and message, add an endpoint that calls `confirm`, turn confirmations on in `server.py`, and let the frontend show the service's question.

## A confirmation can run on another item than the one it asked about

**High.** A held request remembers only the item id, and SQLite reuses the id of the newest deleted row (the item table has no `AUTOINCREMENT`). So: the console asks "Delete task 1 'Gym'?"; meanwhile the web app (which does not confirm) deletes Gym and creates "Tax return", which gets id 1; the user answers yes and "Tax return" is deleted. The same gap lets a held series edit run on a series that changed since the question. Fix both: hold a fingerprint of what the question described (kind, id, title, and the series size for series edits) and have `confirm` raise `ConflictError` when the stored item no longer matches; and stop id reuse with `sqlite_autoincrement=True` on the item table. Tests: `tests/unit/service/test_confirmation_security.py::test_a_token_never_deletes_an_item_the_user_was_not_asked_about`, `tests/unit/persistence/test_security.py::test_ids_of_deleted_items_are_not_reused`.

## Web API accepts any Host header

**High.** The API has no authentication and trusts any `Host` header. Binding to 127.0.0.1 does not stop DNS rebinding: a web page on `evil.example` re-resolves its name to 127.0.0.1, and the browser then treats the API as same-origin, so the page can read and change every item. Fix: add Starlette's `TrustedHostMiddleware` with `localhost`, `127.0.0.1` (and the test client's host) in `create_app`. Test: `tests/integration/web/test_security.py::test_requests_for_another_host_are_refused`.

## Concurrent lists duplicate recurring occurrences

**Medium.** Listing tasks or events stores missing occurrences (`Series.materialize`) with a read-then-insert and no uniqueness rule. Two requests at once (FastAPI runs them on a thread pool; the frontend loads several views together) both see a date as missing and both insert it, so every occurrence in the window is stored twice and stays doubled. Fix: a unique index on `(recurrence_id, begin_date)` for live occurrences plus insert-or-ignore, or one lock around materialization. Test: `tests/unit/service/test_concurrency.py`.

## Out-of-range integers crash calls

**Medium.** Ids, `priority`, `interval`, and `max_occurrences` accept any whole number of at least 1, but SQLite stores at most 2^63-1. A larger number raises `OverflowError`, which is not a domain error: the web API answers 500, and the console exits with a traceback (`Task ID: 99999999999999999999`). Fix: give `_whole` an upper bound (2^63-1, or a smaller sensible one for priority and counts) in `service/requests.py`, and let `_translates_db_errors` turn `OverflowError` into `InvalidInputError` for reads too. Tests: `tests/unit/service/test_boundaries.py`, `tests/unit/persistence/test_security.py`, `tests/integration/web/test_security.py`, `tests/integration/console/test_hostile_input.py`.

## Dates near the calendar limits crash calls

**Medium.** Date math in the service overflows near `date.min` / `date.max` and raises `OverflowError` (web 500, console traceback): the weekly summary for a week that ends after 9999-12-31, `include_past_unfinished` with a window starting on 0001-01-01, and a recurring task whose copied deadline falls after 9999-12-31. Fix: reject such dates in the builder, or clamp the computed dates. Tests: `tests/unit/service/test_boundaries.py`, `tests/integration/console/test_hostile_input.py`.

## Record values outside the stored precision are changed silently

**Medium.** The service accepts any finite `Decimal`, but the column is `Numeric(12, 2)` and SQLite stores it as a float. `1e400` is stored as infinity and read back as `Decimal('Infinity')`, after which listing that month's records or its overview fails with 500 (JSON cannot hold infinity) until the record is deleted; `0.005` becomes `0.01`; 17 significant digits lose the last ones. Fix: in `RequestBuilder.set_value`, reject values with more than 2 decimal places or more than 10 integer digits. Tests: `tests/unit/service/test_boundaries.py`, `tests/integration/web/test_security.py`.

## Listing far from a series anchor is slow

**Medium.** `rule_dates` counts from the series anchor one step at a time, so listing a window far from it walks every date in between: a daily series anchored on 0001-01-01 costs about 3 million steps (0.8 s) per series per list, and a few such series stall every task list (denial of service). Fix: jump straight to the first step at or after the window start (`(start - anchor) // period`) for daily and weekly rules, and the month count for monthly and yearly rules. Test: `tests/unit/service/test_recurrence_cost.py`.

## No length limits on text fields

**Medium.** Title, description, unit, location, link, record class (beyond the tag rule), and the user's name have no length limit and tags have no count limit. The schema declares `String(255)`, `String(20)`, and so on, but SQLite ignores them, so a 1 MB title is stored and sent back in every list; on MySQL the same input fails or is truncated. Fix: limits as domain constants checked in the builder (and the web schemas reading the same constants). Tests: `tests/unit/service/test_input_security.py`, `tests/integration/web/test_security.py`.

## Event links accept any URL scheme

**Medium.** `link` takes any text, including `javascript:` and `data:` URLs, and the web frontend renders it as `<a href>`. React 19 blocks `javascript:` links, but `data:` links and any other frontend built from SPEC.md are exposed (stored XSS). Fix: accept only `http`, `https`, and `mailto` links in `RequestBuilder.set_link`. Tests: `tests/unit/service/test_input_security.py`, `tests/integration/web/test_security.py`.

## Database URL with password is logged

**Medium.** `PersistenceFactory.config_db` logs the full database URL at INFO, so a MySQL password lands in `procday.log` (and in the test log). Fix: log `make_url(url).render_as_string(hide_password=True)`. Test: `tests/unit/persistence/test_factory.py::test_the_database_password_is_not_logged`.

## Control characters in text reach the terminal

**Medium.** The console prints titles, tags, units, and assistant replies as stored. Text that came in through the web API, MCP, or a model can hold ANSI escape sequences that clear the screen, fake output, or set the terminal title. Fix: replace control characters (except tab) when rendering in `views.py` and `flows/ask.py`. Test: `tests/integration/console/test_hostile_input.py::test_control_characters_in_stored_text_are_not_sent_to_the_terminal`.

## User name is not validated

**Low.** `set_up_user` accepts an empty name and names of any length; `None` reaches the database and comes back as `ConflictError` carrying the database's message ("NOT NULL constraint failed: user_profile.name") instead of `InvalidInputError`. Fix: check the name (and email/address types and lengths) in `UserService.set_up`. Tests: `tests/unit/service/test_users.py`.

## Log lines carry unescaped caller text

**Low.** Some log lines embed caller-supplied values as they are: the tool catalog logs a model's `id` argument and the assistant logs unknown conversation ids. A newline in them forges extra log lines (log injection). Fix: log such values with `!r`. Test: `tests/unit/service/test_logging.py`.

## Deeply nested JSON crashes the request

**Low.** A request body nested a few thousand levels deep makes the JSON decoder raise `RecursionError`, which FastAPI answers with 500 instead of 422. One request costs only itself, but it shows up as a server error. Fix: an exception handler for `RecursionError` returning 422, or a body-depth check. Test: `tests/integration/web/test_security.py::test_deeply_nested_json_is_a_client_error`.

## MCP retried calls settle a confirmation for any tool

**Low.** On MCP 2026-07-28, `CatalogTool._answered` confirms whatever token the sealed `request_state` carries, whichever tool the retried call names, and ignores its arguments. A client that replays the state of `delete_task` on a call to `get_task` runs the delete. The state is sealed by FastMCP, so this needs a misbehaving client, which could approve anyway; still, a token should only settle the call that raised it. Fix: seal the tool name with the token and check it. Test: `tests/unit/presentation/mcp/test_catalog_tool.py`.

## Assistant runs any number of tool calls per round

**Low.** One model reply may hold any number of tool calls, and every one runs. A model misled by text in a tool result (prompt injection) can make thousands of unconfirmed changes (creates and updates) in one turn. Fix: cap the calls per reply (for example 16) and answer the rest with an error result. Test: `tests/unit/service/test_assistant_security.py`.

## Console exits with a traceback on Ctrl+C

**Low.** `ConsoleApp.run` handles Ctrl+D (`EOFError`) but not Ctrl+C (`KeyboardInterrupt`), so Ctrl+C at any prompt ends the app with a Python traceback. Fix: treat `KeyboardInterrupt` inside a flow like `:cancel`, and at the main menu like quit. Test: `tests/integration/console/test_keyboard.py`.

## Tags containing a slash cannot be renamed on the web

**Low.** `PATCH /api/tags/{name}` takes the tag in the path, and Starlette decodes `%2F` before routing, so a tag such as `work/home` never reaches the endpoint (405). Fix: take the old name in the body or as a `{name:path}` parameter. Test: `tests/integration/web/test_validation.py::test_a_tag_with_a_slash_can_be_renamed`.

## A recurring occurrence can lose its date

**Low.** A recurring task or event needs its date on create, but an update may clear `target_date` / `begin_date` of an occurrence. The occurrence is then "moved" to no date: the original is cancelled and an undated copy stays in the series, and completing it creates no next occurrence. Fix: in `Series.store_edit` (or the handlers' `_check_item`), reject clearing the date of an item with a `recurrence_id`. Test: `tests/unit/service/test_defensive_paths.py::test_a_recurring_occurrence_keeps_its_date`.

## SQLite does not enforce foreign keys

**Low.** SQLite checks foreign keys only after `PRAGMA foreign_keys=ON`, which `PersistenceFactory` never sets, so the schema's foreign keys and `ON DELETE CASCADE` rules do nothing: an item can name a user that does not exist, and rows deleted outside the ORM leave orphans behind. The ORM's own cascades hide this today. Fix: a `connect` event listener that runs the pragma for SQLite engines. Test: `tests/unit/persistence/test_security.py::test_an_item_cannot_point_at_a_missing_user`.

## Topics are handled as plain dataclasses

**Low.** `ItemKind` and `ReportKind` are dataclasses, so code that checks for dataclasses first never reaches the code meant for topics. `Topic.__repr__` never runs (each subclass generates its own `__repr__`), and `to_json` turns a kind into `{"name", "label", "model": <class>}`, which `json.dumps` cannot encode, because its `is_dataclass` branch comes before the `Topic` branch. No result holds a kind today, so nothing breaks yet. Fix: declare the subclasses with `repr=False`, and move the `Topic` check above the dataclass check in `to_json`. Tests: `tests/unit/domain/test_domain.py::test_topics_print_as_their_label`, `tests/unit/service/test_defensive_paths.py::test_kinds_inside_results_become_their_label`.

## Console summaries use the system date

**Low.** `flows/summary.py` defaults the weekly summary to `date.today()` and computes "last month" itself, instead of using the service's today. With a service on another clock (tests, or a future time-zone setting) the defaults disagree with every other "today", and the default is business logic in the UI. Fix: default from `ctx.service.today()`, or let the service own the default month. Test: `tests/integration/console/test_summaries.py::test_summary_defaults_come_from_the_service_today`.
