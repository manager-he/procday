# ProcDay — "Sakura Quest" (anime) frontend

A playful, anime-style ProcDay UI in a single `index.html`: no build step, no libraries, no internet. It follows the rules in [../README.md](../README.md) and is built from this file and [../../openapi.json](../../openapi.json).

It is also the **example of a frontend anyone can customize**, including with an AI assistant that is not good at complex code. That goal shapes every choice below: one file, plain HTML/CSS/JavaScript, clearly marked sections, and a few patterns used the same way throughout.

```sh
uv run procday-web --dev --frontend anime     # http://127.0.0.1:8000
```

## Look and feel

* A pastel sky (pink to lavender) with falling sakura petals; a deep indigo-to-plum night sky in dark mode, following the operating system.
* Manga panels: cards, buttons, and dialogs have thick dark outlines, rounded corners, and a hard offset shadow; buttons press down when tapped.
* A mascot, **Mochi** (a round rice-cake cat drawn from plain SVG shapes), greets the user from a speech bubble by time of day with a random cheer. Toasts are speech bubbles too.
* Rounded system fonts only (`ui-rounded`, Hiragino Maru Gothic, Arial Rounded); no web fonts.
* One colour per item kind: tasks pink, events sky blue, reminders amber, records green.
* Item kinds have themed names, set in `SETTINGS.names`: tasks are **Quests**, events **Episodes**, reminders **Memos**, records **Stats**.
* Motion: petals fall and Mochi bobs; both stop when the user prefers reduced motion.

## Layout and mobile

* Phones first. Below 760px: one column, a bottom tab bar with emoji icons, editors as bottom sheets, safe-area insets respected, inputs at 16px so iOS does not zoom.
* From 760px: pill tabs under the header, two columns on Today, centred dialogs.
* Nothing scrolls sideways at 390px.

## First launch

If `GET /api/user` is 404, Mochi asks "What should I call you?" and a welcome card with a name field calls `POST /api/user`.

## Pages (hash routes: `#/today`, `#/quests`, …)

* **Today** ("Today's episode"): today's agenda (`/api/reports/agenda` for today) with a quick add that creates a quest dated today; the weekly completion rate as a striped **EXP bar**; "Due today" (tasks with a deadline today, `by=deadline`, `status=todo`, minus those already in the agenda); up to five open memos.
* **Quests**: open tasks with undated and past-unfinished ones, grouped by the server's fields in the server's order: Overdue (`overdue`), Today (`days_to_start`, or else `days_to_end`, ≤ 0), This week (≤ 7), Later, Someday (no date). Quick add (undated).
* **Schedule**: seven days from today (`/api/reports/daily-agenda`), with previous / next week and Today buttons. Each day is a card; events show time range or "All day", place, link, status.
* **Memos**: reminders, with a Show done / Hide done toggle.
* **Stats**: one month (previous / next), the monthly overview's record count and totals per unit as tiles, totals by tag, and the month's records newest first.
* **Recap**: the weekly summary with previous / next week: the EXP bar, then cleared and still-open quests.

Rows: a checkbox for tasks and reminders (completes or reopens), a coloured dot for events and records. The title opens the editor. Meta line: priority badge (P1–P3), planned day and time, deadline (red when `overdue`), repeat icon, place, link (only `http(s)`), description, and `#tags`. Days read "Today" / "Tomorrow" / "Sun, Nov 29"; times "09:30".

## Editors

One dialog for all kinds, built from the field lists in `FORMS`. On create, empty fields are left out so the server applies its defaults; on edit, every field is sent and empty ones are sent as `null`, which clears them. Tags are typed comma-separated. A task or event can repeat (daily / weekly / monthly / yearly) on create; an event's status can be set on edit. Records suggest units from `/api/units`. Editing a recurring item notes that shared fields change the whole series. Edit dialogs have a Delete button.

## Confirmation

The frontend never asks on its own. When a call answers `428`, a small "Are you sure?" dialog shows the server's question; Yes posts the token to `/api/confirmations`, No leaves everything as it was.

## Assistant

When `GET /api/assistant` says `available`, Mochi appears as a round floating button. It opens "Ask Mochi": a chat with the user's messages on the right and replies on the left. A reply's `pending` question shows inline with Yes / No (`/api/assistant/confirmations`). A reply that ran tools refreshes the page. An expired conversation (404) is restarted with the same message.

## How the file is organised

The header comment of `index.html` is the guide. Sections, from "edit freely" to "do not edit":

1. **THEME**: CSS variables for colours, fonts, outline, and shadow (light and dark).
2. **STYLES**: one block per piece (header, nav, cards, rows, forms, dialogs, chat, toasts, petals).
3. **LAYOUT**: the page skeleton; the code finds its parts by id.
4. **SETTINGS**: app and mascot names, pages (order, icon, label), item names, greetings, cheers, toast messages.
5. **PAGES**: one async function per page, returning `html\`...\``.
6. **PIECES**: reusable bits (page title, item row, task groups, EXP bar) and the editor field lists (`FORMS`).
7. **ACTIONS**: what each `data-action` button and `data-form` form does.
8. **CORE**: the `html` template that escapes every value, the API client (`get` to read; `change` to write, which also handles confirmation, the toast, and the refresh), date helpers, dialogs, toasts, the router, and start-up.

Rules that keep a customized copy working: build HTML only with `html\`...\``; wire buttons with `data-action` and an entry in `ACTIONS`, never `onclick`; talk to the server only through `get` and `change`; show what the server returns instead of deciding it.
