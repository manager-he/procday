# Interaction Overview

* Use a terminal natural-language interface for personal daily planning.
* On first launch, create a user and store the user ID in a local environment file.
* Future roadmap includes a web UI for statistics and todo lists.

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

# Statistics

## Statistics 01 Weekly summary

* Show counts and lists of completed and unfinished tasks for the current week.