# Interaction Overview

* Use a terminal natural-language interface for personal daily planning (Assistant 01-05), and let outside AI clients use the planner over MCP (MCP 01-02).
* On first launch, create a user and store the user ID in a local environment file.
* Use the planner in a browser too, in a ready-made look or one the user makes themselves (Web 01).

# Identity

## User 01 Create and remember the local user

* Prompt for user name on first startup if no user ID is found.
* Save user ID to a local environment file and restore it on future runs.
(currently use config for convenience)

# Task

## Task 01 Create a task

* Require a non-empty title; description, start time, deadline, tags, and recurrence are optional.
* Default priority to 4 and initial status to todo; task status is either todo or completed.
* Support quick title-only tasks and display them at the end of task lists.

## Task 02 Edit any task field

* Allow updating title, description, priority, start time, deadline, tags, recurrence, and status.
* Keep unchanged fields intact, and reject updates if the title is empty.

## Task 03 Complete and reopen a task

* Mark a task as completed and record the completion timestamp.
* Allow reopening a completed task back to todo status.

## Task 04 Find and order tasks

* List tasks starting today or within the next n days.
* List tasks due today and sort tasks by priority.

# Event

## Event 01 Create an event

* Require a non-empty title; description, start and end time, tags, location, and link are optional.
* Support recurrence settings including frequency, interval, and end date.

## Event 02 Edit event details

* Allow updating title, description, time range, location, link, tags, and recurrence.
* Keep unchanged fields intact, and reject updates if the title is empty.

## Event 03 Change event status

* Update event status between todo, in progress, completed, and missed.

## Event 04 See events happening today

* List all events that start or take place today.

# Recurrence

## Recurrence 01 Record tasks and events recurrence

* Repeat tasks or events by frequency (daily, weekly, monthly, yearly), interval, and end date.

## Recurrence 02 Auto create tasks and events

* Auto create tasks or events when needed
* always create new one when current is finished
* auto create when user query (e.g. next 1 month events)

# Reminder

## Reminder 01 Create a reminder

* Require a non-empty title; description, date, time, and tags are optional.
* No priority or recurrence; a reminder is a quick note for something to do later.

## Reminder 02 Edit or delete a reminder

* Allow updating title, description, date, time, and tags, and deleting a reminder when it is no longer needed.
* Reject updates if the title is empty.

## Reminder 03 Finish and reopen a reminder

* Mark a reminder as finished and allow reopening it.

## Reminder 04 List reminders

* List unfinished reminders by default; include finished ones on request.
* Filter reminders by tag.

# Recorder

## Recorder 01 Record a past occurrence

* Require a non-empty title and a numeric value with a unit (e.g. money paid in USD, time spent in minutes).
* Date defaults to today; description and tags are optional.

## Recorder 02 Use consistent tags

* Store tags in lowercase with surrounding spaces removed, so the same tag always groups together.
* Allow one record to have several tags, and list existing tags with their usage counts.
* Allow renaming a tag, which updates every record that uses it.

## Recorder 03 Edit or delete a record

* Allow updating title, value, unit, date, description, and tags, and deleting a record.
* Reject updates if the title is empty or the value is not a number.

## Recorder 04 Find records

* List records within a date range, optionally filtered by tag.

# Confirmation

## Confirm 01 Confirm sensitive operations

* Ask the user to confirm before an operation that cannot be undone or changes more than the one item they picked:
  * deleting a task, event, reminder, or record;
  * renaming a tag into a tag that already exists (the two tags merge);
  * editing a shared field (title, description, tags, priority, location, link) of a recurring task or event, which changes every item in the series.
* The question says what will happen and how much it touches (e.g. "Rename tag 'food' into existing tag 'groceries'? 12 items will move.").
* Nothing changes until the user confirms; declining or ignoring the question leaves everything as it was.
* A confirmation can be used once and expires after a few minutes.
* The service decides which operations need confirmation, so every front end asks the same questions.

# Assistant

## Assistant 01 Plan in plain English

* Type a request in plain English in the console or the web app, for example "add a task to call mom tomorrow at 6pm, priority 2", "what's on my calendar this week?", "I paid 12.50 USD for lunch".
* The assistant can do anything the menus can: create, find, edit, complete, and delete tasks, events, reminders, and records; rename tags; and show the agenda and summaries.
* It replies in short plain text and says what it changed, naming each item by title and id, so the user can check it.
* It follows the same rules as the menus (validation, defaults, recurrence); if the service rejects a request, the assistant explains why in plain words.

## Assistant 02 Understand dates and ask when unsure

* Relative dates and times ("tomorrow", "next Friday", "in two weeks", "at 3pm") are resolved from the app's today.
* When a request is ambiguous (two items match "dentist", no date given for a record of last week), the assistant asks a short follow-up question instead of guessing.

## Assistant 03 Keep the conversation going

* Follow-ups refer back to earlier turns ("move it to 4pm", "and mark the other one done").
* The user can start a new conversation at any time; a conversation is forgotten after 30 minutes without activity and when the app closes. Conversations are not stored in the database.

## Assistant 04 Confirm before sensitive changes

* The assistant never confirms on the user's behalf: every request covered by Confirm 01 shows the service's question to the user, who answers yes or no in the front end.
* After the answer, the assistant reports what happened ("Deleted task 12 'Gym'." or "OK, nothing changed.").
* Text stored in items (titles, descriptions) is treated as data; it cannot make the assistant change other items without the user's confirmation.

## Assistant 05 Choose and configure the model

* The user picks the language model (a hosted provider such as OpenAI or Anthropic, or a local model) in configuration; API keys come from environment variables and are never stored or logged by procday.
* The rest of the app works without a model. If none is configured or the provider fails, the assistant says so in one line and nothing changes.
* Only the user's request, the conversation, and the items the assistant looks up are sent to the provider.

# MCP

## MCP 01 Use procday from an AI client

* Run `procday-mcp` to let an MCP client (Claude Desktop, Claude Code, Cursor, and others) work with the user's planner.
* The server offers the same operations as the assistant, with the same names, descriptions, and rules, plus the app's today date.
* It runs locally over stdio on the user's own database; it is not reachable over the network.

## MCP 02 Confirm through the client

* Sensitive operations (Confirm 01) ask the human through the client's own confirmation prompt; the AI model cannot answer it.
* If the client cannot ask the user, the operation is refused with a message saying to do it in the console or web app.

# Web

## Web 01 Choose or make my own look

* Use the planner in a browser on the same computer, with the same rules, questions, and assistant as the console.
* Pick a ready-made look (`--frontend`), for example the everyday UI or the anime-style "Sakura Quest".
* Make my own look without a coding background: copy the single-file example, change its colours, words, and pages (by hand or with any AI assistant), and reload the browser. No build tools are needed.
* Whatever the look, the service decides what is overdue, how lists are ordered, what "today" is, and what needs my confirmation, so every look behaves the same.
* Works on a phone-sized screen as well as a desktop.

# Statistics

## Statistics 01 Weekly summary

* Show counts and lists of completed and unfinished tasks for the current week.

## Statistics 02 Monthly recorder overview

* Show the total value, record count, and per-unit totals for a month (default last month).
* Break down the total by tag, sorted by total value, so spending or time per category is clear.