# Issues

Each entry found by a test names that test. Known-issue tests are strict xfails (see [docs/testing.md](docs/testing.md#known-issue-tests)): when a fix makes one pass, remove its marker and this entry together.

Severity: **High** can lose or expose data without the user's doing; **Medium** lets bad input crash a call or corrupt stored data; **Low** is hardening or a narrow edge.

## Web app has no assistant yet

The assistant (Assistant 01-04) is in the console only. To add it: `POST /api/assistant/messages {message, conversation_id?}` and `POST /api/assistant/confirmations {conversation_id, token, approve}` returning `AgentReply`, plus `DELETE /api/assistant/conversations/{id}`; build the assistant in `server.py` with `build_assistant`. It needs confirmations on, so fix the issue below first. `Assistant` is not thread-safe, and FastAPI runs sync endpoints on a thread pool, so guard it with a lock.

## Web app does not use Confirm 01 yet

The web app builds its service with confirmations off, so its sensitive calls run without the service asking. The default frontend still hard-codes its own delete confirmation, and series-wide edits and tag merges run without a question. To fix: map `ConfirmationRequired` to an HTTP response carrying the token and message, add an endpoint that calls `confirm`, turn confirmations on in `server.py`, and let the frontend show the service's question.

## Web API accepts any Host header

**High.** The API has no authentication and trusts any `Host` header. Binding to 127.0.0.1 does not stop DNS rebinding: a web page on `evil.example` re-resolves its name to 127.0.0.1, and the browser then treats the API as same-origin, so the page can read and change every item. Fix: add Starlette's `TrustedHostMiddleware` with `localhost`, `127.0.0.1` (and the test client's host) in `create_app`. Test: `tests/integration/web/test_security.py::test_requests_for_another_host_are_refused`.

## Two programs on one database can still duplicate recurring occurrences

**Low.** `Service` runs one call at a time, which stops the web app's threads from storing the same recurring occurrence twice. The lock is per process, so the console and the web app listing the same window at the same instant on one database file could still both store it. A unique index cannot fix this, because moving an occurrence onto another series date deliberately leaves two items on that date. Fix if it ever matters: start materializing transactions with SQLite's `BEGIN IMMEDIATE`, so the read and the insert hold the write lock together.

## Control characters in text reach the terminal

**Medium.** The console prints titles, tags, units, and assistant replies as stored. Text that came in through the web API, MCP, or a model can hold ANSI escape sequences that clear the screen, fake output, or set the terminal title. Fix: replace control characters (except tab) when rendering in `views.py` and `flows/ask.py`. Test: `tests/integration/console/test_hostile_input.py::test_control_characters_in_stored_text_are_not_sent_to_the_terminal`.

## Deeply nested JSON crashes the request

**Low.** A request body nested a few thousand levels deep makes the JSON decoder raise `RecursionError`, which FastAPI answers with 500 instead of 422. One request costs only itself, but it shows up as a server error. Fix: an exception handler for `RecursionError` returning 422, or a body-depth check. Test: `tests/integration/web/test_security.py::test_deeply_nested_json_is_a_client_error`.

## MCP retried calls settle a confirmation for any tool

**Low.** On MCP 2026-07-28, `CatalogTool._answered` confirms whatever token the sealed `request_state` carries, whichever tool the retried call names, and ignores its arguments. A client that replays the state of `delete_task` on a call to `get_task` runs the delete. The state is sealed by FastMCP, so this needs a misbehaving client, which could approve anyway; still, a token should only settle the call that raised it. Fix: seal the tool name with the token and check it. Test: `tests/unit/presentation/mcp/test_catalog_tool.py`.

## Console exits with a traceback on Ctrl+C

**Low.** `ConsoleApp.run` handles Ctrl+D (`EOFError`) but not Ctrl+C (`KeyboardInterrupt`), so Ctrl+C at any prompt ends the app with a Python traceback. Fix: treat `KeyboardInterrupt` inside a flow like `:cancel`, and at the main menu like quit. Test: `tests/integration/console/test_keyboard.py`.

## Tags containing a slash cannot be renamed on the web

**Low.** `PATCH /api/tags/{name}` takes the tag in the path, and Starlette decodes `%2F` before routing, so a tag such as `work/home` never reaches the endpoint (405). Fix: take the old name in the body or as a `{name:path}` parameter. Test: `tests/integration/web/test_validation.py::test_a_tag_with_a_slash_can_be_renamed`.

## Console summaries use the system date

**Low.** `flows/summary.py` defaults the weekly summary to `date.today()` and computes "last month" itself, instead of using the service's today. With a service on another clock (tests, or a future time-zone setting) the defaults disagree with every other "today", and the default is business logic in the UI. Fix: default from `ctx.service.today()`, or let the service own the default month. Test: `tests/integration/console/test_summaries.py::test_summary_defaults_come_from_the_service_today`.
