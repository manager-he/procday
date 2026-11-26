# Frontends

Each folder here is one complete, independent ProcDay UI (a theme or layout). The backend does not know any of them by name: `procday-web --frontend <name>` serves `frontends/<name>/dist/`, and `default` is used when the option is left out. Adding, replacing, or deleting a frontend never needs a change to Python code.

## Rules every frontend follows

1. **Self-contained.** Everything lives in `frontends/<name>/`: its own `package.json`, `package-lock.json`, `node_modules/`, sources, and `SPEC.md`. No frontend imports from another, and nothing outside its folder imports from it.
2. **Specified in `SPEC.md`.** Pages, features, and look and feel in plain language. Together with the API contract, this is enough to rebuild the frontend from scratch.
3. **Built from the shared contract.** API types are generated from `../../openapi.json` (that is, `web/openapi.json`) and are never written by hand.
4. **HTTP only.** It calls same-origin `/api/...` endpoints and nothing else. During development, its dev server forwards `/api` to `http://127.0.0.1:8000`.
5. **Builds to `dist/`.** `npm run build` writes a static site with `dist/index.html`, using root-relative asset paths (`/assets/...`). Paths without a file extension that are not under `/api` are answered with `index.html`, so client-side routes such as `/tasks/3` work.
6. **Handles both error shapes.** `detail` is a string for service errors; for request-shape errors (422 from FastAPI) it is a list of `{loc, msg, type}`.
7. **First launch.** `GET /api/user` returns 404 until the user is set up; the UI then asks for a name and calls `POST /api/user`.
8. **Local tools only.** Every tool is a dev dependency in its `package.json`; nothing is installed globally. `node_modules/` and `dist/` are git-ignored.

## Adding a frontend

```sh
cd src/procday/presentation/web/frontends
mkdir <name>              # write <name>/SPEC.md, then build the frontend from it and ../../openapi.json
cd <name> && npm install && npm run build
uv run procday-web --frontend <name>
```

To make it the default, rename its folder to `default` (keeping the old one under another name).
