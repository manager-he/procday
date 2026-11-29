# ProcDay

ProcDay is a personal planner for one person on their own computer: tasks, events, reminders, records (things that happened, with a value and unit, like "5 km run" or "12.50 USD lunch"), and weekly and monthly summaries. It has several front ends over the same rules:

* **Console** (`procday`): a terminal app with menus.
* **Web app** (`procday-web`): a browser UI on `127.0.0.1`, with a choice of looks, including one you can customize without a build step.
* **Assistant**: plan in plain English with any [LiteLLM](https://docs.litellm.ai/docs/providers) model, in the console or the web app.
* **MCP server** (`procday-mcp`): let an AI client such as Claude Desktop, Claude Code, or Cursor use your planner.

Every front end uses the same service, so the rules (what is overdue, how lists are ordered, what "today" is) are the same everywhere. Deleting an item, editing a whole recurring series, and merging tags always ask you first.

## Requirements

* Python 3.14 or newer and [`uv`](https://docs.astral.sh/uv/)
* Node.js 22.12 or newer, only to build the default web UI

## Quick start

```sh
uv sync
uv run procday --dev           # console with sample data
uv run procday-web --dev       # web app with sample data on http://127.0.0.1:8000 (build the UI first, see below)
```

`--dev` uses a fresh in-memory database with a "Dev user" profile and sample tasks, events, reminders, and records; nothing is saved. Without it, the first run asks for your name and creates a SQLite database at `~/.procday/procday.db`, which later runs reopen. ProcDay is single-user. `--db ./procday.db` picks another database file; `--dev` and `--db` cannot be combined. Logs go to `~/.procday/procday.log`, never to the screen.

## Web App

The default UI (React + TypeScript) is built once with npm; its build is not in the repository:

```sh
cd src/procday/presentation/web/frontends/default
npm install
npm run build                  # writes dist/, which procday-web serves
cd -
uv run procday-web --dev
```

Open http://127.0.0.1:8000. Run `npm run build` again after pulling changes to the UI. Without a build, the server says "No built frontend" and serves only the API.

To skip Node entirely, use **Sakura Quest**, an anime-style UI in a single `index.html` with no build step:

```sh
uv run procday-web --dev --frontend anime
```

It is also the example to copy for your own look: copy `frontends/anime/` to `frontends/<name>/`, change colours, words, and pages in its `index.html` (by hand or with an AI assistant; the file explains its sections and rules at the top), reload the browser, and start it with `--frontend <name>`.

Options:

```sh
uv run procday-web --frontend <name>          # a UI in src/procday/presentation/web/frontends/<name>, or a path
uv run procday-web --model openai/gpt-5-mini  # show the chat assistant (or set PROCDAY_MODEL)
uv run procday-web --port 9000                # default 8000
```

The server listens on `127.0.0.1` only and has no login: do not expose it to a network. The JSON API is under `/api`, with interactive docs at `/docs`. For UI development (`npm run dev` with live reload), the API contract, and the rules every frontend follows, see [docs/webapp.md](docs/webapp.md) and [frontends/README.md](src/procday/presentation/web/frontends/README.md).

## Assistant (plain English)

Pick a [LiteLLM model](https://docs.litellm.ai/docs/providers) and set its provider's API key:

```sh
export GEMINI_API_KEY=...      # or OPENAI_API_KEY, ANTHROPIC_API_KEY; none for a local Ollama model
uv run procday --model gemini/gemini-3.5-flash-lite       # console: choose "a  Ask" in the main menu
uv run procday-web --model gemini/gemini-3.5-flash-lite   # web app: the round chat button
```

Instead of `--model`, you can set `PROCDAY_MODEL` once. Type requests such as "add a task to call mom tomorrow at 6pm", "what's on this week?", or "I paid 12.50 USD for lunch". Sensitive changes show you the question and wait for your yes; the assistant cannot answer for you. Without a model there is no Ask entry or chat button, and nothing is sent anywhere. With one, only your messages, the conversation, and the items the assistant looks up are sent to the provider.

## MCP Server

`procday-mcp` lets an MCP client use your planner over stdio (same `--dev` / `--db` options; run `procday` once first to set up your profile). For example, in a client's MCP config:

```json
{"mcpServers": {"procday": {"command": "uv", "args": ["--directory", "/path/to/procday", "run", "procday-mcp"]}}}
```

Sensitive changes are confirmed by you through the client's prompt; a client that cannot ask is refused. Dev setup, the request flow, and adding operations: [docs/agent.md](docs/agent.md).

## Using the Console

Choose a section from the main menu (Tasks, Events, Reminders, Records, Summaries, and Ask when a model is set), then an action. Tasks have upcoming and due-today lists, create, edit, complete, and reopen. Events have today's view, a date-range agenda, create, edit, and status changes. Reminders and records have create, list, edit, status, and delete; records also have tags and monthly totals. Summaries show the weekly task summary and the monthly record overview.

Dates use `YYYY-MM-DD`, times `HH:MM`, months `YYYY-MM`. Press Enter to accept a shown default or skip an optional value; while editing, enter `-` to clear an optional field. `:cancel` or Ctrl+C abandons the current action, `b` goes back, and `q` (or Ctrl+C at the main menu) quits.

## Development

```sh
uv run pytest                               # all tests; no network or server needed
uv run python scripts/export_openapi.py     # after any API change (a test fails while web/openapi.json is stale)
```

Design and internals: [docs/architecture.md](docs/architecture.md), [docs/interface.md](docs/interface.md), [docs/webapp.md](docs/webapp.md), [docs/agent.md](docs/agent.md), and [docs/testing.md](docs/testing.md). Requirements are in [docs/userStory.md](docs/userStory.md), and known problems in [issues.md](issues.md).

## License

[MIT](LICENSE)
