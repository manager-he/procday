# Layered Architecture

## Layers

1. **Presentation** (`src/procday/presentation/console/`) owns terminal input, prompts, menu navigation, first-launch profile setup, formatting, and interaction flows. It depends on `ServiceInterface` and domain types only. It must not import persistence or database modules.
   **Web** (`src/procday/presentation/web/`) is a second presentation adapter. `api/` is a thin FastAPI layer: `schemas.py` converts JSON to and from service types (the HTTP contract), `routes.py` maps each endpoint to one service call, and `app.py` maps `NotFoundError`/`ConflictError`/`InvalidInputError` to 404/409/422 and serves the built frontend. `frontends/<name>/` each hold one independent UI with no Python; a frontend talks to the backend only over HTTP and knows it only through the shared `web/openapi.json`, exported by `scripts/export_openapi.py`. `procday-web --frontend <name>` picks which build to serve, so adding a UI needs no backend change. Console and web never import each other.
2. **Service** (`src/procday/service/`) owns application and business behavior. `Service` is the public facade with a small topic-based API (`get`, `list`, `create`, `update`, `delete`, `report`, `rename_tag`, plus `user` / `set_up_user`). Every item, report, and tag call becomes a `Request` built by `RequestDirector` and `RequestBuilder` and is carried out by the topic's handler in `service/handlers/` (`ItemHandler` subclasses per item kind, `ReportHandler` subclasses for the agenda and summaries, `TagHandler`). `Series` keeps recurring tasks and events in step and is shared by the task and event handlers. `service/timing.py` holds two decorators: `Timed` adds day counts and finished/overdue flags to one item, and `TimedService` wraps a service so every item it returns is `Timed`; front ends that want them (the web API) wrap the service, others do not. Reports made of other requests (agenda, monthly overview) are `CompositeHandler`s that run child item handlers. `Service` opens one unit of work per call and hands it down, so a call and everything it triggers commit or roll back together. The app is single-user: `ServiceContext` resolves the one user's id and puts it on every request, while storage keeps `user_id` on every row so it can hold more users later.
3. **Persistence** (`src/procday/persistence/`) owns repository and unit-of-work implementations. Its contracts (`ItemQuery`, the repository interfaces, and the `UnitOfWork` protocol) live in `persistence/interface.py`. SQLite is the default storage backend for the console.
4. **Domain** (`src/procday/domain/`) holds data only: the entities and their vocabulary (statuses, defaults, recurrence frequencies), `RecurrenceRule`, the typed kind keys, summaries, and public errors shared across layers. All behaviour — validation, recurrence date math, series rules — lives in the service layer.

Logging is configured by the composition root. The interactive console writes user-facing output to its injected terminal; application logging is sent to `~/.procday/procday.log`, not the terminal.

## Composition and Runtime

`src/procday/bootstrap.py` is the shared composition root: it configures logging and persistence, creates the service, and in dev mode sets up a "Dev user" profile and seeds sample data (`procday/dev_data.py`) through the service. `src/procday/main.py` parses CLI options and starts `ConsoleApp`, which asks for a name on first launch; `presentation/web/server.py` (`procday-web`) does the same for the web app on `127.0.0.1`.

Normal mode stores data in `~/.procday/procday.db` (or the path passed to `--db`). Schema creation is non-destructive; existing data is retained. Development mode uses an isolated in-memory SQLite database and deterministic sample data for the current date. It does not alter the normal database.

The console package contains `Terminal`, `Prompter`, pure formatters in `views.py`, and independent workflows under `flows/`. Prompts retry invalid typed input; `:cancel` abandons the current action, `-` clears an optional field while editing, and `b` returns from a section.

## Dependency Rules

- Presentation calls use cases through `ServiceInterface`; they never create repositories or units of work.
- Service modules access data through the persistence abstractions supplied by `ServiceContext`, and import only `procday.persistence.interface` from the persistence package.
- Domain types may cross layer boundaries, but presentation formatting remains outside the domain.
- Tests enforce both import boundaries (presentation to persistence, service to persistence implementations) with AST checks.
