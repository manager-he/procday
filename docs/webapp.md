# Web App

ProcDay's web app is a second presentation adapter next to the console. It has two parts that share nothing but an API contract:

* **Backend** ([web/api/](../src/procday/presentation/web/api/)): a thin FastAPI layer over `ServiceInterface`. It holds no business logic; every endpoint is one service call.
* **Frontends** ([web/frontends/](../src/procday/presentation/web/frontends/)): one or more independent browser UIs (themes or layouts). Each talks to the backend only over HTTP and knows it only through the shared contract [web/openapi.json](../src/procday/presentation/web/openapi.json). The backend knows none of them by name.

The app is single-user, like the console: there is no login, and the server listens on `127.0.0.1` only.

---

# Run

```sh
uv run procday-web                    # ~/.procday/procday.db on http://127.0.0.1:8000
uv run procday-web --dev              # in-memory database with the "Dev user" profile and sample data
uv run procday-web --db ./procday.db  # a different database file
uv run procday-web --frontend anime  # serve web/frontends/anime (no build step) instead of the default UI
uv run procday-web --frontend ~/ui   # or any folder holding a frontend (or a dist/ inside it)
uv run procday-web --model openai/gpt-5-mini   # turn on the assistant (default: $PROCDAY_MODEL)
uv run procday-web --port 9000
```

`--dev` and `--db` cannot be combined. `--frontend` defaults to `default`. The web app builds its service with confirmations on (Confirm 01), like the console and the MCP server. Interactive API docs are at `/docs`. A frontend with a build step (a `package.json` or a `dist/`) is served from its `dist/`; one without is served from its folder. If that folder has no `index.html` (for example, a frontend that was never built), only the API is available. Logs go to `~/.procday/procday.log`.

`http://127.0.0.1:8000/docs` Swagger UI
`http://127.0.0.1:8000/redoc` read-only documentation,

---

# Layout

```
src/procday/
├── bootstrap.py              # shared composition root: logging, storage, service (console and web)
├── dev_data.py               # sample data for --dev
└── presentation/web/
    ├── server.py             # `procday-web` entry point: parse options, build the service, run uvicorn
    ├── api/
    │   ├── schemas.py        # the HTTP contract: Pydantic input and output models
    │   ├── routes.py         # endpoints; each converts its input and makes one service call
    │   ├── assistant.py      # assistant endpoints, and LockedAssistant (one call at a time)
    │   ├── app.py            # create_app(service, frontend_dir, assistant): routes, errors, hosts, frontend
    │   └── contract.py       # renders the OpenAPI document every frontend is built from
    ├── openapi.json          # the shared contract; generated, never edited by hand
    └── frontends/            # no Python; see "Frontends" below
        ├── README.md         # the rules every frontend follows
        ├── default/          # served when --frontend is left out (React, built to dist/)
        ├── anime/            # "Sakura Quest": one index.html, no build step
        └── <name>/           # any other theme or layout, selected with --frontend <name>
scripts/export_openapi.py     # writes web/openapi.json
```

## Dependency Rules

* `web/api` depends on `ServiceInterface`, domain types, and service topics only, like the console. It never imports persistence or database modules; [test_architecture.py](../tests/unit/test_architecture.py) enforces this.
* Console and web never import each other (also enforced by the layering test).
* The backend never imports, builds, or templates frontend code. Its only link to a frontend is serving the static files of the build that `--frontend` selects.
* Frontends never share code with each other or with the backend; they share only `web/openapi.json`.
* Composition (creating storage and the service) happens in [bootstrap.py](../src/procday/bootstrap.py), which `main.py` and `server.py` both call.

---

# Backend

## Design

* **The service decides everything.** Input models only convert JSON into Python types (`date`, `time`, `Decimal`, `RecurrenceRule`) and reject unknown fields. Required fields, ranges, status rules, tag normalization, and recurrence behavior are all checked by the service's request builder.
* **Only what the client sent is passed on.** `In.to_service()` keeps just the fields present in the request body, and list endpoints drop query parameters that were not given. The service therefore applies its own defaults, and the update rule carries over unchanged: on `PATCH`, a field left out keeps its value and a field sent as `null` is cleared.
* **Outputs are read from domain objects.** Output models (`TaskOut`, `EventOut`, …) are built with `model_validate(domain_object)`. They never include `user_id`.
* **Day counts come from the service.** `create_app` wraps the service in `TimedService`, so every item arrives decorated with `days_to_start`, `days_to_end`, `finished`, and `overdue`, computed by the service from its own clock. The web layer only copies them out.
* **Choices come from the domain.** Status values, recurrence frequencies, and list choices are built from the domain and service constants, so the contract cannot drift from them.
* **Errors are mapped in one place** (`app.py`), including `ConfirmationRequired`, which becomes a `428` carrying the service's question and token.
* **Only this machine's names are served.** `TrustedHostMiddleware` accepts the `Host` headers `localhost` and `127.0.0.1` (any port) and answers others with 400, so a page that re-resolves its own domain to 127.0.0.1 (DNS rebinding) cannot reach the API.
* **"Today" is the service's.** `GET /api/today` returns it; frontends measure "today", "tomorrow", and default periods from it, not from the browser's clock.
* **The assistant is optional.** `create_app(..., assistant=...)` wraps it in `LockedAssistant`, because the assistant keeps conversations in memory and FastAPI runs endpoints on a thread pool.
* **Endpoints are plain `def`**, because the service and SQLAlchemy are synchronous; FastAPI runs them in a thread pool.

## Conventions

| | |
|---|---|
| Dates | `YYYY-MM-DD` |
| Times | input `HH:MM` or `HH:MM:SS`; output `HH:MM:SS` |
| Timestamps | ISO 8601 (`completed_at`) |
| Record values | JSON numbers (exact `Decimal` inside the service) |
| Item type | every item has `kind`: `task`, `event`, `reminder`, or `record` |
| Day counts | `days_to_start` (tasks, events, reminders, records) and `days_to_end` (tasks, events): days from today, negative in the past, `null` when the date is not set |
| Progress | `finished` (completed or missed) and `overdue` (unfinished and the end date, or else the start date, has passed) on tasks, events, and reminders |
| Record date | `record_date` (stored as the item's `begin_date`) |

## Errors

| Status | Cause | `detail` |
|---|---|---|
| 404 | `NotFoundError`: unknown id, or no user set up yet | message string |
| 409 | `ConflictError`: e.g. setting up the user twice | message string |
| 422 | `InvalidInputError`: a service rule rejected a value | message string |
| 422 | Request shape rejected before the service: unknown field, wrong JSON type, malformed date | FastAPI's list of `{loc, msg, type}` |
| 428 | `ConfirmationRequired`: the call was held until the user says yes (see Confirmation) | the question, plus `confirmation: {token, question}` |
| 503 | `ModelUnavailableError`: the assistant's model failed; nothing changed | message string |
| 400 | any other `ProcdayError` | message string |
| 422 | A request body nested too deeply to decode (400 on Python 3.12, whose JSON decoder fails earlier) | message string |
| 400 | A `Host` header other than `localhost` or `127.0.0.1` | plain text |

## Endpoints

All paths are under `/api`. Created items return `201`; deleting returns `200` with the deleted item.

### User

| Method | Path | Body | Result |
|---|---|---|---|
| GET | `/user` | | `UserOut`; 404 before first-launch setup |
| POST | `/user` | `name`*, `email`, `address` | `UserOut`; 409 if the user exists |

Item, report, and tag calls return 404 until the user is set up.

| Method | Path | Result |
|---|---|---|
| GET | `/today` | `{today}`: the service's current date; works before setup too |

### Items

Each kind has the same five endpoints:

| Method | Path | Body | Result |
|---|---|---|---|
| GET | `/{kind}` | | list (filters below) |
| POST | `/{kind}` | `*Create` | created item |
| GET | `/{kind}/{id}` | | item |
| PATCH | `/{kind}/{id}` | `*Update` | updated item |
| DELETE | `/{kind}/{id}` | | deleted item |

`{kind}` is `tasks`, `events`, `reminders`, or `records`. Fields (`*` = required on create):

| Kind | Create / update fields | Update only |
|---|---|---|
| tasks | `title`*, `description`, `target_date`, `target_time`, `ddl_date`, `ddl_time`, `tags`, `priority` (1 = highest), `recurrence` (create only) | `status`: `todo`, `completed` |
| events | `title`*, `description`, `begin_date`, `begin_time`, `end_date`, `end_time`, `tags`, `location`, `link`, `recurrence` (create only) | `status`: `todo`, `in progress`, `completed`, `missed` |
| reminders | `title`*, `description`, `begin_date`, `begin_time`, `tags` | `status`: `todo`, `completed` |
| records | `title`*, `value`*, `unit`*, `description`, `record_date` (default today), `record_class`, `tags` | |

`recurrence` is `{frequency, interval, end_date, max_occurrences}`, with `frequency` one of `daily`, `weekly` (default), `monthly`, `yearly` and `interval` defaulting to 1. A recurring item needs its date (`target_date` or `begin_date`).

List filters (query parameters):

| Kind | Parameters | Default |
|---|---|---|
| tasks | `start`, `end` or `days` (from today, at most 365); `by` = `begin` \| `deadline`; `include_undated`; `include_past_unfinished` (unfinished tasks dated before the window); `status` = `todo` \| `completed`; `order` = `date` \| `priority` \| `completion` (latest completed first) | today and the next 60 days, by date and time, undated last |
| events | `start`, `end`; `match` = `starting` \| `spanning` | today only, by date and time |
| reminders | `include_finished`, `tag` | unfinished only; open first, then by date and time, undated last |
| records | `start`*, `end`*, `tag`, `order` = `date` \| `newest` | oldest first |

Date windows for tasks, events, and the agendas are at most 366 days.

Recurring tasks and events behave as in the service:

* Listing them stores the occurrences the window calls for.
* Completing a recurring task or finishing an event creates its next occurrence.
* Changing a shared field (title, description, tags, priority, location, link) applies to the whole series.
* Moving an occurrence to another date returns a new item with a new `id`; the original is cancelled.
* Deleting an occurrence cancels it, so the series does not recreate it. Cancelled items never appear in any response.

### Reports

| Method | Path | Parameters | Result |
|---|---|---|---|
| GET | `/reports/agenda` | `start`*, `end`* | tasks and events in the window by date and time, told apart by `kind` |
| GET | `/reports/daily-agenda` | `start`*, `end`* | `[{day, entries}]` for every day of the window; events appear on each day they run |
| GET | `/reports/weekly-summary` | `reference_date` (default today) | `week_start`, `week_end`, `completed_count`, `unfinished_count`, `completion_rate` (0–1), `completed_tasks`, `unfinished_tasks` |
| GET | `/reports/monthly-overview` | `year`*, `month`* | `month_start`, `record_count`, `totals_by_unit` (unit → number), `tag_totals` (`tag`, `unit`, `total`, `count`) |

### Tags

| Method | Path | Input | Result |
|---|---|---|---|
| GET | `/tags` | `kind` = `task` \| `event` \| `reminder` \| `record` (default all kinds) | `[{name, count}]` |
| PATCH | `/tags/{name}` | body `{new_name}` | `{renamed}`: how many items carried the tag. `name` may contain `/` (sent as `%2F`) |

### Units

| Method | Path | Input | Result |
|---|---|---|---|
| GET | `/units` | | `[{name, count}]`: record units, most used first |

### Confirmation (Confirm 01)

Deleting an item, editing a shared field of a recurring item, and renaming a tag into an existing tag answer `428` instead of running:

```json
{"detail": "Delete task 5 'Gym'?", "confirmation": {"token": "…", "question": "Delete task 5 'Gym'?"}}
```

Nothing has changed yet. Show the question; on yes, send the token:

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/confirmations` | `{token}` | what the held call would have returned: the item (told apart by `kind`), or `{renamed}`. 404 when the token is unknown, used, or expired (after 5 minutes) |

On no, do nothing; the held call expires.

### Assistant (Assistant 01-04)

| Method | Path | Body | Result |
|---|---|---|---|
| GET | `/assistant` | | `{available}`: false when the server has no model |
| POST | `/assistant/messages` | `message`*, `conversation_id` (leave out to start one) | `AgentReplyOut`. 404 without a model or for an expired conversation; 503 when the model fails |
| POST | `/assistant/confirmations` | `conversation_id`*, `token`*, `approve`* | `AgentReplyOut`: the assistant's report after the held change ran (yes) or was dropped (no) |
| DELETE | `/assistant/conversations/{id}` | | 204; unknown ids are ignored |

`AgentReplyOut` is `{conversation_id, text, actions: [{tool, ok, error}], pending}`. When `pending` is `{token, question}`, a sensitive change is waiting: ask the user and answer with `/assistant/confirmations`. Sending a new message instead declines it. Refresh the UI after a reply whose `actions` are not empty.

## Changing the API

1. Edit [schemas.py](../src/procday/presentation/web/api/schemas.py) and [routes.py](../src/procday/presentation/web/api/routes.py). A new service field usually needs only a new field on the matching `Create`, `Update`, and `Out` models.
2. Run `uv run python scripts/export_openapi.py` to refresh `web/openapi.json`. [test_contract.py](../tests/integration/web/test_contract.py) fails until you do.
3. Update each frontend from the new contract (see below).

---

# Frontends

Frontends are plug-ins: each folder in `web/frontends/` is a complete, independent UI, and a new theme or layout is a new folder, never a backend change. The rules every frontend follows are in [frontends/README.md](../src/procday/presentation/web/frontends/README.md); in short:

* **Self-contained.** Its own sources and `SPEC.md` (and, with a build step, its own `package.json`, lockfile, and `node_modules/`); nothing shared with other frontends.
* **Rebuildable from two files.** Its `SPEC.md` (pages, features, look and feel, in plain language) and the shared `web/openapi.json`. A frontend with a build step generates API types from the contract, so an API change shows up as a compile error rather than a silent bug.
* **HTTP only.** It calls same-origin `/api/...`. During development its dev server forwards `/api` to port 8000.
* **Served as static files.** `procday-web --frontend <name>` serves `frontends/<name>/dist/` for a frontend with a build step, or the folder itself for one without. Paths without a file extension outside `/api` are answered with `index.html`, so the frontend can route on the client (`/tasks/3`) without the backend knowing its pages. Pages are sent with `Cache-Control: no-cache`, so after switching `--frontend` the browser revalidates (a `304` in the log just means "unchanged") instead of showing the previous UI from its cache.
* **First launch.** On `GET /api/user` → 404 it shows a setup screen and calls `POST /api/user`.
* **Errors.** It shows `detail` when it is a string, and each entry's `msg` when it is a list.
* **The server decides.** "Today" comes from `/api/today`; a `428` is answered by showing the server's question and posting its token to `/api/confirmations`.
* **Local tools only.** Nothing is installed globally; `node_modules/` and `dist/` are git-ignored, and frontend sources and `node_modules` are excluded from the Python wheel.

The `default` frontend ([frontends/default/](../src/procday/presentation/web/frontends/default/), specified by its [SPEC.md](../src/procday/presentation/web/frontends/default/SPEC.md)) uses Vite + React + TypeScript + Tailwind, TanStack Query for data, and `openapi-fetch` with types generated from the contract on every `npm run dev` / `npm run build`. Another frontend may use any stack that follows the rules.

The `anime` frontend ([frontends/anime/](../src/procday/presentation/web/frontends/anime/), [SPEC.md](../src/procday/presentation/web/frontends/anime/SPEC.md)) is the lightweight alternative: one `index.html` of plain HTML, CSS, and JavaScript, with no build step, no libraries, and no network access beyond `/api`. It is meant to be copied and changed by people without a coding background, with or without an AI assistant, so it is split into marked sections from "change freely" (theme, settings, pages) to "do not edit" (the API client, which handles errors, confirmation, and refreshing). Edit the file and reload the browser.

## Development

```sh
uv run procday-web --dev                  # backend on :8000
cd src/procday/presentation/web/frontends/default
npm install
npm run dev                               # UI on :5173, /api forwarded to :8000
npm run build                             # writes dist/, served by procday-web at /
```

## New Theme or Layout

Create `frontends/<name>/` with a `SPEC.md`, build it from that and `web/openapi.json`, run `npm run build` if it has a build step, and start `uv run procday-web --frontend <name>`. For a quick custom look, copy `frontends/anime/` and edit its `index.html`. To change an existing frontend when requirements change, edit its `SPEC.md` (and re-export `openapi.json` if the API changed), then regenerate it.

---

# Testing

* [tests/integration/web/test_api.py](../tests/integration/web/test_api.py) drives the real app with FastAPI's `TestClient` on an in-memory SQLite service. It covers first-launch setup, the task lifecycle (including partial update and clearing), input errors, recurring tasks, events and the agenda, reminders, records and the monthly overview, the weekly summary, tags, dev mode across request threads, serving a built frontend, and answering client-side routes with `index.html` while missing assets and unknown `/api` paths stay 404.
* [tests/integration/web/test_validation.py](../tests/integration/web/test_validation.py) sends every kind of bad request to every endpoint and checks each is a 4xx that stores nothing.
* [tests/integration/web/test_security.py](../tests/integration/web/test_security.py) covers cross-site requests, the `Host` header, mass assignment, path traversal into the frontend folder, and requests that must not be a 500 (see [testing.md](testing.md#security-testing)).
* [tests/integration/web/test_confirmation.py](../tests/integration/web/test_confirmation.py) covers Confirm 01 over HTTP: the `428` shape, confirming deletes of every kind, series edits, and tag merges, and single-use tokens.
* [tests/integration/web/test_assistant.py](../tests/integration/web/test_assistant.py) drives the assistant endpoints with a scripted model: availability, tool runs, answering a pending confirmation, ending a conversation, and a failing model.
* [tests/integration/web/test_contract.py](../tests/integration/web/test_contract.py) checks that `web/openapi.json` matches the API.
* [tests/integration/web/test_server.py](../tests/integration/web/test_server.py) checks how `--frontend` picks the folder to serve, including a frontend with no build step and an unbuilt one with a build step (never served from its sources).

Web tests call the app as `http://127.0.0.1:8000` (`local_client` in the web `conftest.py`), because the API refuses other `Host` headers, including the test client's default `testserver`.
* [tests/unit/test_architecture.py](../tests/unit/test_architecture.py) checks the import rules above.

The in-memory SQLite database uses one shared connection (`StaticPool` in [factory.py](../src/procday/persistence/factory.py)). Without it, each request thread of the web server would open its own empty in-memory database in `--dev` mode.
