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
uv run procday-web --frontend anime  # another UI from src/procday/presentation/web/frontends/<name>
uv run procday-web --model openai/gpt-5-mini   # turn on the chat assistant (or set PROCDAY_MODEL)
```

The server listens on `127.0.0.1:8000` only (single user). The JSON API is under `/api`, with interactive docs at `/docs`. The chosen frontend (`default` unless `--frontend` is given) is served at `/`: its `dist/` build when it has a build step, or its folder as it is (like the single-file `anime` UI). The chat button appears only when a model is set, as in the console; see [Assistant](#assistant-plain-english) for API keys. After changing the API, run `uv run python scripts/export_openapi.py` to refresh the shared `web/openapi.json` (a test fails while it is stale). See [docs/webapp.md](docs/webapp.md).

## Assistant (plain English)

Pick a [LiteLLM model](https://docs.litellm.ai/docs/providers) and set its provider's API key, then choose `a  Ask` from the main menu:

```sh
export OPENAI_API_KEY=...            # or ANTHROPIC_API_KEY, GEMINI_API_KEY; none for a local Ollama model
uv run procday --model openai/gpt-5-mini   # or set PROCDAY_MODEL
```

Type requests such as "add a task to call mom tomorrow at 6pm" or "what's on this week?". `:new` starts a new conversation and `b` goes back. Deletes, tag merges, and edits to a whole recurring series ask you first; the assistant cannot answer for you. Without a model, the menu has no Ask entry and nothing is sent anywhere.

## MCP Server

`procday-mcp` lets an MCP client such as Claude Desktop, Claude Code, or Cursor use your planner over stdio (same `--dev` / `--db` options; run `procday` once first to set up your profile). For example, in a client's MCP config:

```json
{"mcpServers": {"procday": {"command": "uv", "args": ["--directory", "/path/to/procday", "run", "procday-mcp"]}}}
```

Sensitive changes are confirmed by you through the client's prompt; a client that cannot ask is refused. Dev setup, the request flow, and adding operations: [docs/agent.md](docs/agent.md).

## Using the Console

Choose a section from the main menu, then select an action. Tasks support upcoming and due-today lists, create, edit, complete, and reopen. Events support today's view, a date-range agenda, create, edit, and status changes. Reminders and records support their full create, list, edit, status, and delete workflows; records also support tags and monthly totals. Summaries provide the weekly task view and monthly record overview.

Dates use `YYYY-MM-DD`; times use `HH:MM`; months use `YYYY-MM`. Empty input accepts a displayed default or skips an optional value. During editing, enter `-` to clear an optional field. Enter `:cancel` at any prompt to abandon the current action. Use `b` to return to the previous menu and `q` to quit.

## Tests

```sh
uv run pytest
```

See [docs/architecture.md](docs/architecture.md), [docs/interface.md](docs/interface.md), and [docs/testing.md](docs/testing.md) for implementation details.
