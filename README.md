# ProcDay

ProcDay is an interactive terminal application for daily planning, events, reminders, personal records, and summaries.

## Run

Requires Python 3.14 or newer and `uv`.

```sh
uv sync
uv run procday
```

The first run asks for your name, sets up your profile, and creates a SQLite database at `~/.procday/procday.db`. ProcDay is single-user: later runs open the same profile. The database is persistent and is not reset when the application starts.

To choose a different database file:

```sh
uv run procday --db ./procday.db
```

To launch with a clean, in-memory database preloaded with sample tasks, events, reminders, and records:

```sh
uv run procday --dev
```

Dev mode is isolated from the normal database and uses a built-in "Dev user" profile. `--dev` and `--db` cannot be used together. Application logs are written to `~/.procday/procday.log` and do not appear in the interactive terminal.

## Web App

```sh
uv run procday-web                   # same --dev / --db options as the console; --port to change 8000
uv run procday-web --frontend <name> # serve another UI from src/procday/presentation/web/frontends/<name>
```

The server listens on `127.0.0.1:8000` only (single user). The JSON API is under `/api`, with interactive docs at `/docs`. The chosen frontend's build (`frontends/<name>/dist/`, `default` unless `--frontend` is given) is served at `/` when present. After changing the API, run `uv run python scripts/export_openapi.py` to refresh the shared `web/openapi.json` (a test fails while it is stale). See [docs/webapp.md](docs/webapp.md).

## Using the Console

Choose a section from the main menu, then select an action. Tasks support upcoming and due-today lists, create, edit, complete, and reopen. Events support today's view, a date-range agenda, create, edit, and status changes. Reminders and records support their full create, list, edit, status, and delete workflows; records also support tags and monthly totals. Summaries provide the weekly task view and monthly record overview.

Dates use `YYYY-MM-DD`; times use `HH:MM`; months use `YYYY-MM`. Empty input accepts a displayed default or skips an optional value. During editing, enter `-` to clear an optional field. Enter `:cancel` at any prompt to abandon the current action. Use `b` to return to the previous menu and `q` to quit.

## Tests

```sh
uv run pytest
```

See [docs/architecture.md](docs/architecture.md), [docs/interface.md](docs/interface.md), and [docs/testing.md](docs/testing.md) for implementation details.
