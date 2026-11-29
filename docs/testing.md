# Testing

```sh
uv run pytest                                  # everything; must pass before you finish (~8 s)
uv run pytest --cov                            # with line and branch coverage (settings in pyproject.toml)
uv run pytest tests/unit/service               # one layer
uv run pytest -rx                              # also list the known-issue tests and their issues
uv run pytest --runxfail                      # run known-issue tests as normal tests, to see why they fail
PROCDAY_TEST_MYSQL_URL=mysql+pymysql://user:pass@localhost:3306/test_db uv run pytest   # adds the MySQL cases
```

The suite has about 1,070 tests: all pass, none is currently a [known-issue test](#known-issue-tests) (the mechanism stays for the next issue found), and 4 MySQL cases are skipped unless a server is configured. No test sleeps, needs a server or the network, or depends on the wall clock or machine speed.

## Goals

1. **Unit tests** cover every service rule, edge case, and boundary value. They are the main coverage target: the service and persistence layers stay at or near 100% of lines and branches.
2. **Integration tests** drive each front end the way a person or client does: menus, typed input, Ctrl+D and Ctrl+C, HTTP requests, MCP calls, including wrong and hostile input.
3. **Security tests** in every layer try to break a rule the app relies on: ownership, confirmation, input limits, and the localhost-only boundary. A failure found this way goes to [issues.md](../issues.md), not into a quiet fix.

## Layout

The tree mirrors `src/procday`. A test sits with the layer it checks; a security test sits with the layer that should enforce the rule.

```
tests/
  conftest.py            shared fixtures (below); checks that known-issue tests name real issues
  fakes.py               ScriptedModel (a ChatModel playing preset replies), FixedClock, say()/use()
  known_issues.py        known_issue(): a strict xfail tied to an issues.md heading
  unit/
    test_architecture.py         layer import rules (AST checks); logger setup
    domain/                      kinds, errors, summary arithmetic, dataclass defaults
    persistence/                 repositories against in-memory SQLite (MySQL opt-in)
      test_orm_model.py            tables, columns, ORM inheritance
      test_users.py, test_items.py, test_reminders_and_records.py, test_recurrences.py, test_tags.py
      test_item_query.py           ItemQuery validation, one test per find() condition, query count
      test_unit_of_work.py         commit, rollback, closing; the in-memory unit of work
      test_factory.py              schema creation and upgrade, clean mode, what is logged
      test_security.py             SQL injection, exact tag matching, user scoping, error translation
    service/
      test_requests.py, test_validation.py, test_operations.py     request building and value checks
      test_tasks.py, test_events.py, test_reminders.py, test_records.py, test_getters.py
      test_rule_dates.py, test_series.py, test_series_lifecycle.py  recurrence math and series rules
      test_listing_order.py, test_summary.py, test_handlers.py      reports, orders, composites, unit of work
      test_service_behavior.py, test_users.py, test_timing.py, test_confirmation.py
      test_tool_catalog.py, test_assistant.py                       tools and the assistant
      test_input_security.py       mass assignment, wrong types, cross-kind and cross-user access, text limits
      test_boundaries.py           smallest and largest ids, numbers, dates, windows, record values
      test_confirmation_security.py  token strength, single use, expiry, binding, logging
      test_assistant_security.py   prompt injection, a misbehaving model, tool-call limits
      test_concurrency.py          concurrent calls on a file database
      test_recurrence_cost.py      work per list must not grow with the distance to the anchor
      test_logging.py              no content or secrets in logs; no forged log lines
      test_defensive_paths.py      guards a handler or helper keeps even when called directly
    llm/test_litellm_model.py      LiteLLM wire format and failures, with a stand-in completion()
    presentation/                  console prompts, views, ConfirmingService; MCP tool internals
  integration/
    test_entry_points.py         the three programs' flags and safety settings; bootstrap
    console/                     scripted sessions on the real service
      test_tasks.py, test_events.py, test_reminders.py, test_records.py, test_summaries.py, test_ask.py
      test_navigation.py, test_empty_states_and_cancellation.py, test_smoke.py
      test_keyboard.py             Ctrl+D / Ctrl+C at every level, :cancel, b, q, odd keystrokes
      test_hostile_input.py        hostile and extreme input; terminal escape sequences
    web/                         FastAPI TestClient on the real service
      test_api.py                  every endpoint's happy path; frontend serving; today
      test_validation.py           every bad request per endpoint is a 4xx and stores nothing
      test_security.py             CSRF, DNS rebinding, mass assignment, path traversal, 500s
      test_confirmation.py         Confirm 01 over HTTP: 428, /confirmations, single-use tokens
      test_assistant.py            the assistant endpoints with a scripted model
      test_contract.py, test_server.py
    mcp/                         a real FastMCP client in memory, both protocol eras
      test_server.py               tools, calls, approve / decline / no-elicitation
      test_security.py             bad tools and arguments, annotations, series and merge confirmations
```

## Conventions

- **Names are sentences** that state the rule: `test_a_token_works_only_once`, not `test_confirm_2`.
- **Fixtures** (root `conftest.py`): `factory` (in-memory SQLite), `service` (user set up), `clock` (a `FixedClock` on Monday 2026-03-02 09:00 that a test moves with `clock.advance(...)`), `clocked_service`, `confirming_service` (fixed clock, confirmations on, as the console and MCP build it), and `sql_statements` (every SQL statement run). Persistence tests add `db_factory` and `db_owner`; console tests add `app_service`, `run_app`, and the `CTRL_D` / `CTRL_C` keys for scripts; web tests add `client`, `new_client`, and `local_client(app)` (the API serves only `localhost` / `127.0.0.1` hosts); MCP tests add `service` and `server`.
- **Doubles, not mocks.** The model is `ScriptedModel`; time is `FixedClock`; console input is `ScriptedInput`. A test monkeypatches a function only to force an interleaving (`test_concurrency.py`) or count work (`test_recurrence_cost.py`), and it says why.
- **Deterministic.** Cost is measured by counting date steps, not seconds. Races are forced with a barrier, not left to chance.
- **Check the outcome, then the store.** A rejected call asserts both the error type and that nothing changed.
- **Parametrize the variants.** Hostile payloads, bad values, and per-kind cases are tables, so adding a case is one line.

### Known-issue tests

A known-issue test asserts the correct, safe behavior, so it fails today. It is marked with `known_issue("<issues.md heading>")` from `tests/known_issues.py`, which is a strict `xfail`:

- the suite stays green while the issue is open;
- when a fix makes the test pass, the run fails with `XPASS(strict)`, so the fix must remove the marker and the issues.md entry together;
- collection fails if the title does not match an issues.md heading, so the two cannot drift apart.

Where an issue causes a specific exception, `known_issue(..., raises=OverflowError)` keeps an unrelated error from hiding behind the marker. Run with `--runxfail` to see the real failures.

## Security testing

Each threat below is tested in the layer that must stop it, and again through a front end that can deliver it.

| Threat | What the tests try | Where | Result |
| --- | --- | --- | --- |
| SQL injection | Payloads in every text field, tag filter, and tag rename; LIKE wildcards | persistence, service | Safe: stored verbatim, tables intact, filters exact |
| Broken ownership | get, update, delete, rename, and materialize across users; ids of another kind | persistence, service, web | Safe; the repository's `get` is unscoped by design, and `_load` checks the owner |
| Mass assignment | `id`, `user_id`, `recurrence_id`, `completed_at`, `status` on create, `recurrence` on update | service, web, MCP | Safe: rejected, nothing stored |
| Type confusion | Lists, dicts, bytes, bools, floats, and strings where other types belong | service, web, MCP | Safe: `InvalidInputError` / 422 |
| Confirmation bypass | Guessed, reused, expired, foreign, and stale tokens; a model calling `confirm`; MCP state replay | service, assistant, console, MCP | Safe: `confirm` re-asks the question and refuses if it changed, ids are never reused, and an MCP request state settles only the tool that raised it |
| Prompt injection | Instructions stored in a title; a model looping or bursting tool calls | assistant | Safe: deletes wait for the human; at most 16 calls run per reply |
| Cross-site requests | Simple POSTs (text/plain, form, multipart, no type), CORS reads and preflights | web | Safe: no write without a JSON content type; no CORS grant |
| DNS rebinding | Requests with a foreign `Host` | web | Safe: only `localhost` and `127.0.0.1` are served |
| Path traversal | Encoded and double-encoded `..` paths out of the frontend folder; `--frontend` names | web | Safe |
| Denial of service | Huge numbers, extreme dates, huge text, many tags, deep JSON, old series, concurrent lists | all | Safe: limits on numbers, dates, text, and tags; calls run one at a time; deep JSON is a client error (422; 400 on Python 3.12) |
| Stored XSS | `javascript:` and `data:` links | service, web | Safe: only `http`, `https`, and `mailto` links |
| Terminal injection | ANSI escapes in stored text shown by the console | console | Safe: control characters are replaced on output |
| Secrets and privacy in logs | DB password, item content, tokens, forged lines | persistence, service | Safe: password hidden, caller text logged with `repr` |
| Unsafe defaults at startup | Console, MCP, and web start with confirmations on; web binds 127.0.0.1; MCP refuses to start without a user | entry points | Safe |

## Coverage report

Measured with `uv run pytest --cov` (line and branch). Abstract methods and protocol stubs (`raise NotImplementedError`, `...`) are excluded. The presentation layer is tested (console, web, and MCP have unit and integration tests) but left out of this report.

| Layer | Statements | Lines | Branches |
| --- | ---: | ---: | ---: |
| Domain (`domain/`) | 170 | 100% | — |
| Persistence (`persistence/`, `database/`) | 434 | 99.5% | 97.1% (68/70) |
| Service (`service/` without assistant) | 1,227 | 99.5% | 97.3% (216/222) |
| Assistant and tools (`service/assistant/`) | 272 | 99.6% | 97.4% (76/78) |
| Model adapter (`llm/`) | 51 | 100% | 100% |
| Composition (`bootstrap.py`, `main.py`, `dev_data.py`, `logging/`) | 102 | 99.0% | 100% |
| **Total without presentation** | **2,256** | **99.6%** | **97.4% (378/388)** |

Baseline before this reorganization: 94% of lines overall, with `main.py` at 0% and `bootstrap.py` at 64%.

What stays uncovered, and why:

- `handlers/series.py` `_create_next`'s checks for a missing date or anchor: unreachable now that a recurring occurrence keeps its date.
- `persistence/interface.py` `ItemQuery` checks for `on` and `match` values and `persistence/db.py`'s `TypeError` translation: the builder rejects these values first, so only a direct caller could reach them.
- `operations/__init__.py`'s duplicate-operation guard, `assistant/catalog.py`'s fallback `cannot run`, `context.now()`, and `Timed`'s guard against reading `item` recursively: defensive lines that the current operations never reach.

## Findings

Testing found 22 problems. The 15 outside the presentation layer are fixed, and their tests, once known-issue tests, now guard against regressions:

- a held confirmation runs only if the service would still ask the same question, and item ids are never reused, so a yes can no longer delete or edit an item the user was not asked about;
- the service runs one call at a time, so concurrent web requests no longer store recurring occurrences twice;
- out-of-range integers and dates near the calendar limits no longer crash calls;
- text has length limits (title 255, description 10,000, location 255, link 500, unit 20 characters) and an item has at most 20 tags;
- record values must fit the column (10 digits before the point, 2 after);
- listing skips ahead to the window instead of walking from the series anchor;
- event links must be `http`, `https`, or `mailto`;
- the database password is hidden in the log, and caller text is logged with `repr`;
- the user's name is checked;
- one model reply runs at most 16 tool calls;
- a recurring occurrence keeps its date;
- SQLite enforces foreign keys;
- kinds print as their label and serialize as it.

The 7 in the presentation layer are fixed too: the web API refuses foreign `Host` headers and answers deeply nested JSON with 422; a tag with a slash can be renamed on the web; an MCP request state settles only the tool that raised it; the console replaces terminal control characters, treats Ctrl+C like `:cancel` (and as quit at the main menu), and takes summary defaults from the service's today. [issues.md](../issues.md) keeps what is left: one Low limit of the fix for concurrent calls (two programs on one database file), and week and month defaults that the front ends still compute.

The test suite also had problems of its own, now fixed: the MySQL cases errored without a local server and carried a hard-coded database password; `test_db.py` mixed five repositories in 450 lines; tests sat outside their layer (`test_console_app.py` at the integration root, a schema-upgrade test among the series tests); and several files kept private copies of the same clock and fixtures.
