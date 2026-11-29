# ProcDay — default frontend

The everyday ProcDay UI: a calm, clean personal planner for one person on their own computer. It follows the rules in [../README.md](../README.md) and is built from this file and [../../openapi.json](../../openapi.json).

## Look and feel

* Quiet and spacious. Neutral zinc surfaces, one indigo accent, soft rounded cards (`rounded-2xl`, hairline ring, faint shadow), generous whitespace, no heavy borders.
* Inter (bundled locally, no external font requests); comfortable 14–15px body text; tabular numbers for times and values.
* Light and dark themes follow the operating system automatically.
* Each item kind has one colour, used for its icon and small accents only: tasks indigo, events sky, reminders amber, records emerald.
* Priority shows as a small flag: P1 rose, P2 amber, P3 sky, P4 (default) muted.
* Motion is subtle: fades and short slides for dialogs and toasts; nothing bounces.
* Desktop: fixed left sidebar (logo, navigation, user name at the bottom). Below 768px: a top bar and a bottom tab bar. Content is centred with a comfortable maximum width.
* Every list has a friendly empty state with an icon and one line of text.
* Times are shown in the browser's locale (e.g. 9:30 AM); dates as "Thu, Nov 26", with "Today", "Tomorrow", "Yesterday" where they apply.

## First launch

If `GET /api/user` returns 404, show only a centred welcome card: logo, "Welcome to ProcDay", a name field (required) and an optional email, and a "Get started" button that calls `POST /api/user`. Afterwards, go to Today.

## Navigation

Today · Tasks · Calendar · Reminders · Records · Review · Tags. Each page has a header with its title, a short subtitle, and its primary "New …" button where it applies. URLs: `/`, `/tasks`, `/calendar`, `/reminders`, `/records`, `/review`, `/tags`.

## Pages

### Today
* Greeting by time of day with the user's name, and today's full date.
* Three stat cards: tasks left today, events today, open reminders.
* Quick add: one input, "Add a task for today…"; Enter creates a task with today as its target date.
* Schedule (main column): today's agenda (`/api/reports/agenda` for today), untimed items first, then by time, as a vertical timeline. Tasks have a completion checkbox; events show their time range, location, and status.
* Side column: "Due today" (tasks with a deadline today, `by=deadline`) and "Reminders" (up to five open ones, checkbox to finish).

### Tasks
* Quick add bar at the top (title only, undated).
* Loads open tasks in the server's default window, with undated tasks and unfinished tasks from before it (`status=todo`, `include_undated`, `include_past_unfinished`).
* Groups them by the server's fields, keeping the server's order inside each group: Overdue (`overdue`; rose accent), then by `days_to_start` (or else `days_to_end`): Today (0 or less), Tomorrow (1), Next 7 days, Later, and Someday (no date).
* "Completed this week" (collapsed by default) lists the weekly summary's completed tasks.
* A toggle asks the server for `order=priority` instead of `order=date`.
* Each row: round checkbox (complete / reopen), title, short description, target date/time, deadline (rose when past), tags, priority flag, and a repeat icon for recurring tasks. Clicking a row opens the editor.

### Calendar
* A week view: previous / next week buttons, a "Today" button, and a strip of seven day pills with a dot on days that have events.
* Below, each day of the week from `/api/reports/daily-agenda`: its tasks and the events running that day (multi-day events appear on every day they cover), in the server's order. Events show time range or "All day", title, location, link, tags, and a status menu (todo, in progress, completed, missed); tasks show as task rows.
* "New event" opens the editor; clicking an event edits it.

### Reminders
* Filter chips built from the reminder tags, plus a "Show finished" toggle.
* Rows with a checkbox (finish / reopen), title, description, date and time, and tags. Finished ones are muted and struck through.

### Records
* Month switcher (previous / next), defaulting to the current month.
* Summary: record count and one stat card per unit total (`/api/reports/monthly-overview`).
* "By tag": horizontal bars per tag, grouped by unit, sorted by total.
* The month's records grouped by date: title, tags, and value with unit, right-aligned in tabular numbers.

### Review
* The weekly summary (`/api/reports/weekly-summary`), with previous / next week navigation (by a reference date; the week and its label come from `week_start` / `week_end`).
* A completion ring showing `completion_rate`, the two counts, then the completed and unfinished task lists.

### Tags
* All tags with usage counts (`/api/tags`) as a clean list; each can be renamed inline (`PATCH /api/tags/{name}`), showing how many items changed.

## Editors

Dialogs centred on desktop and full-width sheets on mobile; Escape or clicking outside closes them. Forms send only what the API expects: on create, empty optional fields are left out; on edit, every editable field is sent and empty optional fields are sent as `null` (which clears them).

* **Task**: title, description, target date and time, deadline date and time, priority (segmented P1–P4; none selected on create means the server default), tags; on create, recurrence.
* **Event**: title, description, start date and time, end date and time, location, link, tags; on create, recurrence; on edit, status (segmented).
* **Reminder**: title, description, date, time, tags.
* **Record**: title, value, unit (suggestions from `/api/units`), date (empty means the server default, today), tags, description, and record class under "More".
* **Recurrence**: "Does not repeat" or daily / weekly / monthly / yearly, every N, and ends never / on a date / after N times. It needs a date, so the form asks for one when recurrence is set.
* **Tags input**: chips; Enter or comma adds a tag, Backspace removes the last one; suggests existing tags.
* Editing a recurring item shows a short note that title, description, tags, and priority / location / link apply to the whole series.
* Edit dialogs have a Delete button. The frontend never asks on its own; the server decides what needs a yes (see Confirmation).

## Confirmation

Deletes, edits to a whole recurring series, and renaming a tag into an existing one answer `428` with `confirmation: {token, question}`. One shared dialog ("Please confirm", the server's question, No / Yes) handles every such call: on Yes it posts the token to `POST /api/confirmations`, which returns what the original call would have, and the change then completes as usual (refresh, toast, close the editor). On No nothing happens and the editor stays open.

## Assistant

When `GET /api/assistant` says `available`, a round indigo chat button floats bottom-right (above the tab bar on mobile). It opens a dialog: a chat transcript (your messages right, indigo; replies left, muted), a message field with Send, and a "New conversation" button. A reply's `pending` question shows inline with Yes / No, answered through `POST /api/assistant/confirmations`. Every reply that ran tools refreshes all lists. If the conversation has expired (404), the message is sent again in a new one.

## Behaviour

* "Today" is the server's (`GET /api/today`, rechecked every minute), never the browser's clock: Today page, "Today/Tomorrow" labels, default week and month all start from it.
* The frontend presents; it does not decide. Overdue, finished, day counts, ordering, which day an event falls on, completion rates, defaults, and tag normalization all come from the server (`overdue`, `finished`, `days_to_start`, `days_to_end`, list order, daily agenda, weekly summary, contract defaults). Client-side checks (a number for value, a date for recurrence) are hints only.
* After any change, every list on screen refreshes (completing a recurring task can create the next occurrence).
* Errors appear as a toast: `detail` when it is a string, otherwise each entry's `msg`.
* If the page itself fails to render, it shows "Something went wrong on this page. Your data is safe." with a Reload button, never a blank screen.
* Loading shows soft skeleton rows, not spinners.
* Keyboard: `n` opens the page's "New …" editor when no input is focused; Enter submits a dialog form.
