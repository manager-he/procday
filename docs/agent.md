# Assistant and MCP

ProcDay can be used in plain English in two ways (user stories Assistant 01-05 and MCP 01-02 in [userStory.md](userStory.md)):

* **Assistant**: the console's `a  Ask` section. ProcDay runs the language model itself, through LiteLLM.
* **MCP server**: `procday-mcp` offers the same operations as tools to an outside AI client, such as Claude Desktop, Claude Code, or Cursor. The client runs its own model.

Both use one tool catalog built from the service's operation declarations, so they always offer the same operations under the same rules. Interfaces are in [interface.md](interface.md#assistant-and-tools-assistant-01-05-mcp-01-02), and the class diagram is on the "Assistant & MCP" page of [architecture.drawio](architecture.drawio).

## Dev setup

Use Gemini for development and testing: `gemini/gemini-3.5-flash-lite` is fast and cheap.

1. Put the key in `.env` at the repository root. `.env` is git-ignored; never commit it.

   ```sh
   GEMINI_API_KEY=your-key
   ```

2. Load it into your shell. `set -a` exports every variable the file sets, and `set +a` turns that off again:

   ```sh
   set -a && source .env && set +a
   ```

3. Run the console on sample data and choose `a  Ask`:

   ```sh
   uv run procday --dev --model gemini/gemini-3.5-flash-lite
   ```

   You can set `PROCDAY_MODEL=gemini/gemini-3.5-flash-lite` in `.env` instead of passing `--model`.

Without a model, the main menu has no Ask entry and nothing is sent to any provider. Other providers work the same way: set their key variable (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, ...) and pass a [LiteLLM model string](https://docs.litellm.ai/docs/providers), such as `openai/gpt-5-mini`, `anthropic/claude-sonnet-5-5`, or `ollama/llama3.1` (local, no key).

## Using the assistant

```
You: add a task to call mom tomorrow at 6pm, priority 2
Assistant: Added task 17 'Call mom' for 2026-11-28 at 18:00, priority 2.
You: actually move it to 7pm
Assistant: Moved task 17 'Call mom' to 19:00.
You: delete it
Delete task 17 'Call mom'? (y, n) [n]: y
Assistant: Deleted task 17 'Call mom'.
```

* `:new` starts a new conversation and `b` returns to the menu. A conversation is forgotten after 30 minutes idle or when you leave Ask.
* Deletes, tag merges, and edits to a whole recurring series are asked as a yes/no question. The model cannot answer it, and a new message instead of an answer counts as no. On no, the reply is always "OK, nothing changed.": fixed text, not the model's, because a model once reported a declined delete as done.
* If the model fails (bad key, unknown model, network), Ask prints one line and the details go to `~/.procday/procday.log`.

## Running the MCP server

```sh
uv run procday-mcp --dev           # sample data, in memory
uv run procday-mcp                 # your real database (run `procday` once first to set up the profile)
```

To connect a client, add the server to its MCP config. stdio is the only transport:

```json
{"mcpServers": {"procday": {"command": "uv", "args": ["--directory", "/path/to/procday", "run", "procday-mcp", "--dev"]}}}
```

Sensitive changes are confirmed in the client's own prompt. MCP 2026-07-28 clients get an input-required round, and older clients get a pushed elicitation. A client that cannot ask the user is refused. The server writes logs to the log file, never to stdout, because stdout carries the protocol.

## How a request flows

1. The console calls `Assistant.ask(message)`. The assistant sends the system prompt (with today's date), the conversation, and every tool's JSON Schema to `ChatModel.complete`.
2. For each tool call the model returns, `ToolCatalog.call(name, arguments)` parses the JSON with the operation's `Fields` model and makes one service call. The result goes back to the model as JSON, with day counts and overdue flags on every item.
3. This repeats, for at most 8 rounds, until the model answers in text. One reply runs at most 16 tool calls; any more come back to the model as errors, so a misled model cannot make unlimited changes in one turn.
4. If a call needs confirmation, the turn stops with `reply.pending`. The console asks you, then calls `resolve(conversation_id, token, approve)`. The token never appears in a model message.

## Adding an operation

Declare it once in [service/operations/](../src/procday/service/operations/):

```python
class FindHabits(Fields):
    """Find habits with their streaks, optionally by tag."""   # becomes the tool description

    tag: Optional[str] = None
    include_paused: flag("Also include paused habits.") = None

OPERATIONS = item_operations(HABIT, find=FindHabits, create=CreateHabit, update=UpdateHabit)
```

List a new module in `operations/__init__.py`, add a `RequestBuilder.set_*` step for each new field name, and wire its handler. The assistant and MCP server pick it up with no other change. Field models declare types, descriptions, and choices only; the service still applies defaults and checks values.

## Testing

* `uv run pytest` needs no key and no network. Assistant tests use `tests/fakes.ScriptedModel`, which returns scripted replies and records what it was sent. MCP tests drive the server through an in-memory FastMCP client on both protocol versions.
* Before merging prompt or tool-description changes, try them against a real model with the Gemini setup above. Scripted tests prove the wiring, not how well a model picks tools. Useful checks:
  * a relative date ("next Friday");
  * an ambiguous request (two items with the same title) that should get a follow-up question;
  * a delete, which must ask you before anything changes.

## Troubleshooting

| Symptom | Cause |
|---|---|
| No `a  Ask` in the menu | No model: pass `--model` or set `PROCDAY_MODEL`. |
| `Assistant unavailable: ... failed (AuthenticationError)` or `(InternalServerError)` | The key is not loaded in this shell; run `set -a && source .env && set +a` again. The log has the provider's message. |
| `... failed (NotFoundError)` / `BadRequestError` | Wrong model string; check the provider prefix (`gemini/`, `openai/`, ...). |
| `procday-mcp: no ProcDay user yet` | Run `uv run procday` once to set up the profile, or use `--dev`. |
| MCP client refuses a delete | The client cannot show confirmation prompts; make the change in the console. |
