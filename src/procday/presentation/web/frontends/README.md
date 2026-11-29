# Frontends

Each folder here is one complete, independent ProcDay UI (a theme or layout). The backend does not know any of them by name: `procday-web --frontend <name>` serves `frontends/<name>/dist/`, and `default` is used when the option is left out. Adding, replacing, or deleting a frontend never needs a change to Python code.

## Rules every frontend follows

1. **Self-contained.** Everything lives in `frontends/<name>/`: its sources and `SPEC.md`, plus, if it has a build step, its own `package.json`, `package-lock.json`, and `node_modules/`. No frontend imports from another, and nothing outside its folder imports from it.
2. **Specified in `SPEC.md`.** Pages, features, and look and feel in plain language. Together with the API contract, this is enough to rebuild the frontend from scratch.
3. **Built from the shared contract.** It uses the endpoints and shapes in `../../openapi.json` (that is, `web/openapi.json`, also browsable at `/docs`). A frontend with a build step generates its API types from that file instead of writing them by hand.
4. **HTTP only.** It calls same-origin `/api/...` endpoints and nothing else, and loads nothing from the internet. During development, a dev server forwards `/api` to `http://127.0.0.1:8000`.
5. **Served as a static site.** A frontend with a build step (a `package.json`) writes it to `dist/` with `npm run build`, using root-relative asset paths (`/assets/...`); one without a build step (no `package.json`) keeps `index.html` at the top of its folder and is served as it is. Paths without a file extension that are not under `/api` are answered with `index.html`, so client-side routes such as `/tasks/3` work.
6. **Handles both error shapes.** `detail` is a string for service errors; for request-shape errors (422 from FastAPI) it is a list of `{loc, msg, type}`.
7. **First launch.** `GET /api/user` returns 404 until the user is set up; the UI then asks for a name and calls `POST /api/user`.
8. **The server decides.** "Today" comes from `GET /api/today`, never the browser's clock; overdue, finished, day counts, and list order come from the item fields and list order the API returns. The UI presents them.
9. **Asks the server's questions.** A delete, a whole-series edit, or a tag merge may answer `428` with `confirmation: {token, question}`. Show the question; on yes, `POST /api/confirmations {token}`, which returns what the original call would have; on no, do nothing. Never add confirmations of your own.
10. **Local tools only.** Every tool is a dev dependency in its `package.json`; nothing is installed globally. `node_modules/` and `dist/` are git-ignored.

## The frontends here

* `default`: the everyday UI. Vite + React + TypeScript + Tailwind, built to `dist/`.
* `anime`: "Sakura Quest", a playful anime-style theme in one `index.html` with no build step and no libraries. It is the example to copy when someone (or their AI assistant) wants to make their own UI without a toolchain: the file is split into marked sections, from "change freely" (theme, settings, pages) to "do not edit" (API client, router), and its header comment lists the three rules that keep it working.

## Adding a frontend

```sh
cd src/procday/presentation/web/frontends
mkdir <name>              # write <name>/SPEC.md, then build the frontend from it and ../../openapi.json
cd <name> && npm install && npm run build      # only for a frontend with a build step
uv run procday-web --frontend <name>
```

Without a build step, copying `anime/` to `<name>/` and editing its `index.html` is enough.

To make it the default, rename its folder to `default` (keeping the old one under another name).
