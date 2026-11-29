<h1 align="center">ProcDay</h1>

<p align="center">
  <b>Your day, planned your way</b>: tasks, events, reminders, and records in the terminal, the browser, or plain English.
</p>

<p align="center">
  <a href="https://github.com/manager-he/procday/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/manager-he/procday/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
  <img alt="MCP server" src="https://img.shields.io/badge/MCP-server-8A2BE2">
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/today-dark.png">
  <img alt="ProcDay's Today page: the day's schedule, tasks due today, and open reminders" src="docs/images/today-light.png">
</picture>

ProcDay is a personal planner for one person on their own computer. Your data lives on your machine, in one SQLite file.

* 🖥️ **Console**: a fast terminal app with menus (`procday`).
* 🌐 **Web app**: a browser UI on `127.0.0.1` (`procday-web`), on desktop or phone, in light or dark.
* 🎨 **Pick or make your own look**: swap the whole UI with one flag, or copy a single HTML file and restyle it, no build tools needed.
* 💬 **Plain-English assistant**: "add a task to call mom tomorrow at 6pm" with any [LiteLLM](https://docs.litellm.ai/docs/providers) model, in the console or the web app.
* 🔌 **MCP server**: let Claude Desktop, Claude Code, Cursor, or any MCP client use your planner (`procday-mcp`).
* 🔁 **Recurring tasks and events**, deadlines, priorities, and tags.
* 📊 **Records and summaries**: log "5 km run" or "12.50 USD lunch", then see weekly completion and monthly totals.
* 🛡️ **Asks before anything drastic**: deleting, editing a whole series, or merging tags waits for your yes, and no AI can answer for you.

Every front end uses the same service, so the rules (what is overdue, how lists are ordered, what "today" is) are the same everywhere.

### Pick your look

<table>
  <tr>
    <td align="center" width="33%"><img alt="Default UI on a phone: the task list" src="docs/images/default-phone.png" width="240"><br><b>Default</b><br><sub>calm and clean (React)</sub></td>
    <td align="center" width="33%"><img alt="Sakura Quest on a phone: today's episode with the mascot Mochi" src="docs/images/anime-phone.png" width="240"><br><b>Sakura Quest</b><br><sub>anime style, one HTML file</sub></td>
    <td align="center" width="33%"><img alt="Sakura Quest at night: the quest board in dark mode" src="docs/images/anime-dark-phone.png" width="240"><br><b>Sakura Quest at night</b><br><sub>follows your system's dark mode</sub></td>
  </tr>
</table>

## Requirements

* Python 3.12 or newer and [`uv`](https://docs.astral.sh/uv/)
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

<p align="center"><img alt="Sakura Quest on a desktop: schedule, weekly EXP bar, due today, and memos" src="docs/images/anime-desktop.png" width="720"></p>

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

<table>
  <tr>
    <td width="560"><img alt="The web app's assistant chat: 'delete latest task', answered Yes, then 'I have deleted the task Daily language practice'; then 'record the bus spend 2$', answered 'I have recorded bus for 2 USD'" src="docs/images/chatbot-pc.png" width="540"></td>
    <td>With a model set, the round chat button opens the assistant. Here, "delete latest task" waits until you answer <b>Yes</b>, and "record the bus spend 2$" becomes a 2 USD record.<br><br>The service decides what needs a yes, so the question is the same whether a change comes from you, the assistant, or an MCP client. Saying no, or not answering, changes nothing.</td>
  </tr>
</table>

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

```mermaid
flowchart LR
    console["Console<br/>procday"] --> service
    web["Web app<br/>procday-web + any frontend"] --> service
    mcp["MCP server<br/>procday-mcp"] --> service
    service["Service<br/>rules, recurrence, reports, today,<br/>confirmations, assistant tools"] --> storage[("SQLite / MySQL")]
    service -. "only with --model" .-> llm["Language model<br/>(via LiteLLM)"]
```

Front ends only present; every rule lives in the service, and layers depend downward only (tests enforce it).

Design and internals: [docs/architecture.md](docs/architecture.md), [docs/interface.md](docs/interface.md), [docs/webapp.md](docs/webapp.md), [docs/agent.md](docs/agent.md), and [docs/testing.md](docs/testing.md). Requirements are in [docs/userStory.md](docs/userStory.md), and known problems in [issues.md](issues.md).

## License

[MIT](LICENSE)
