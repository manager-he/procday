# Issues

## Web app: business logic outside the service layer

Audit of [presentation/web/](src/procday/presentation/web/), 2026-11-26. The rule: the web app only presents. Sorting, filtering, classification, and rules belong to the service, so every frontend (and the console) behaves the same, and a new frontend does not have to re-implement them.

**Backend API ([web/api/](src/procday/presentation/web/api/)): clean.** Every endpoint converts input, makes one service call, and converts the output. `_given` only drops parameters the client did not send, and `_KIND_BY_LABEL` only maps a URL word to an `ItemKind`. One minor point is listed under W12.

**Default frontend ([frontends/default/src/](src/procday/presentation/web/frontends/default/src/)): business logic found.** Listed below by severity. Each entry has the location, why it is business logic, and a suggested fix in the service.

Purely presentational code needs no change. That covers date and time formatting, "Today" and "Tomorrow" labels, currency display, grouping already-ordered rows under headings, and turning empty form fields into `null`.

### High: contradicts or replaces service rules

**W1. "Overdue" is decided by the frontend**
- Where: [pages/Tasks.tsx:28-42](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L28-L42), [components/items.tsx:33](src/procday/presentation/web/frontends/default/src/components/items.tsx#L33)
- What: the Tasks page puts unfinished tasks whose `target_date ?? ddl_date` is before today into "Overdue". The task row turns a deadline red when `ddl_date < today`. The two use different rules, and neither exists in the service. The bucket boundaries (today, tomorrow, next 7 days, later, someday) are also computed in the UI.
- Fix: define "overdue" once in the service, either as a task list filter (`overdue=true`) or an `overdue` flag on `TaskOut`. Optionally, add a report that returns the buckets.

**W2. Event "finished" disagrees with the domain**
- Where: [components/items.tsx:112](src/procday/presentation/web/frontends/default/src/components/items.tsx#L112)
- What: the UI greys out events whose status is `completed` or `missed`. The domain's `UNFINISHED_STATUSES` (`todo`, `in progress`, `missed`) counts `missed` as **unfinished**. The two layers disagree.
- Fix: decide the rule in the domain, and expose it in the contract (for example a `finished: bool` on `EventOut`) so the UI doesn't hard-code statuses.

**W3. Task ordering is re-implemented, with a different rule**
- Where: [pages/Tasks.tsx:16-18, 41](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L16-L41)
- What: the service already orders tasks (`order_tasks`, with `order=date|priority`). The page ignores that order and re-sorts by `target_date ?? ddl_date`, then time, or by priority. The service sorts by `target_date` only, so the two orders can differ.
- Fix: send `order=priority` when the toggle is on, and keep the server's order inside each group. If the deadline fallback is wanted, add it to `order_tasks`.

### Medium: duplicates service work, or works around a service gap

**W4. Today's agenda is re-sorted by time**
- Where: [pages/Today.tsx:22](src/procday/presentation/web/frontends/default/src/pages/Today.tsx#L22)
- What: the agenda report orders by date, then id ([reports.py:81](src/procday/service/handlers/reports.py#L81)), not by time of day. So the UI sorts by `target_time` / `begin_time` itself.
- Fix: order the agenda by date, then time, then id in `AgendaHandler`, and drop the client sort.

**W5. Calendar works out which days an event covers**
- Where: [pages/Calendar.tsx:10-11, 26](src/procday/presentation/web/frontends/default/src/pages/Calendar.tsx#L10-L26)
- What: `covers()` re-implements the service's `spanning`/`overlaps` rule for each day (`begin_date ≤ day ≤ end_date ?? begin_date`), then re-sorts by start time.
- Fix: a per-day agenda report (for example `/reports/agenda?group=day`) that returns `{date: [entries]}` using the service's own span rule.

**W6. Completed tasks are filtered and sorted in the UI**
- Where: [pages/Tasks.tsx:32, 54](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L32-L54)
- What: the task list has no status filter, so the page splits open from completed by `status`, and sorts completed tasks by `completed_at`.
- Fix: a `status` filter on the task list (`todo` / `completed`), with completed tasks ordered by `completed_at` in the service.

**W7. Reminder order and counts**
- Where: [pages/Reminders.tsx:17-18](src/procday/presentation/web/frontends/default/src/pages/Reminders.tsx#L17-L18)
- What: the page moves finished reminders to the end and counts open ones itself.
- Fix: the service defines reminder order (open first, then date) when `include_finished=true`.

**W8. Monthly tag totals are re-sorted**
- Where: [pages/Records.tsx:33](src/procday/presentation/web/frontends/default/src/pages/Records.tsx#L33)
- What: `tag_totals` already arrive sorted by total ([reports.py:54](src/procday/service/handlers/reports.py#L54)); the page sorts them again. Grouping them under unit headings is presentation; the sort is redundant.
- Fix: remove the sort and keep the server order within each unit. The newest-first ordering of record entries at [Records.tsx:23](src/procday/presentation/web/frontends/default/src/pages/Records.tsx#L23) is a display choice, but it would be cleaner as an `order=newest` option on the record list.

### Low: duplicated rules, defaults, and derived numbers

**W9. Validation and defaults copied from the service**
- Where:
  - Tag normalization: [components/TagInput.tsx:5](src/procday/presentation/web/frontends/default/src/components/TagInput.tsx#L5), [pages/Tags.tsx:17](src/procday/presentation/web/frontends/default/src/pages/Tags.tsx#L17)
  - Default priority 4: [editors/TaskEditor.tsx:19](src/procday/presentation/web/frontends/default/src/editors/TaskEditor.tsx#L19)
  - Record date defaults to today: [editors/RecordEditor.tsx:22](src/procday/presentation/web/frontends/default/src/editors/RecordEditor.tsx#L22)
  - Value must be a number: [RecordEditor.tsx:33](src/procday/presentation/web/frontends/default/src/editors/RecordEditor.tsx#L33)
  - Recurrence needs a date: [TaskEditor.tsx](src/procday/presentation/web/frontends/default/src/editors/TaskEditor.tsx), [EventEditor.tsx](src/procday/presentation/web/frontends/default/src/editors/EventEditor.tsx)
- What: these give instant feedback, and the service still enforces them. But the UI also *sends* the copied priority default. If `DEFAULT_PRIORITY` changes in the domain, tasks created from the web would still get 4.
- Fix: only send priority when the user changes it. Expose defaults in the contract (OpenAPI `default` values) instead of hard-coding them, and keep client checks as hints only.

**W10. Counts and percentages computed in the UI**
- Where: [pages/Today.tsx:23-25](src/procday/presentation/web/frontends/default/src/pages/Today.tsx#L23-L25) ("tasks left", events today, "due today" excluding tasks already in the schedule), [pages/Review.tsx:11](src/procday/presentation/web/frontends/default/src/pages/Review.tsx#L11) (completion rate)
- What: "tasks left" depends on what counts as unfinished. The completion rate is a statistic the weekly summary could own.
- Fix: a small "today" report with these counts, and a `completion_rate` on `WeeklySummaryOut`.

**W11. Policy windows and week definition in the UI**
- Where:
  - The Tasks page loads 14 days back and 60 days ahead: [pages/Tasks.tsx:49](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L49)
  - Unit suggestions come from the last 180 days of records: [editors/RecordEditor.tsx:15-16](src/procday/presentation/web/frontends/default/src/editors/RecordEditor.tsx#L15-L16)
  - Weeks start on Monday: [lib/dates.ts:21](src/procday/presentation/web/frontends/default/src/lib/dates.ts#L21), copied from the service's `weekday()` rule
- What: listing tasks also creates recurring occurrences, so the 60-day window decides how many rows get stored. That's a storage policy, not a display choice.
- Fix: add a "units" report like the tags report. Return `week_start`/`week_end` from the service where weeks matter (the weekly summary already does). Make the default task window a service default.

**W12. Backend contract repeats domain vocabulary**
- Where: [api/schemas.py:20-22, 57](src/procday/presentation/web/api/schemas.py#L20-L57), [api/routes.py:79-81, 88, 129](src/procday/presentation/web/api/routes.py#L79-L129)
- What: status values, recurrence frequencies, and filter choices (`begin|deadline`, `date|priority`, `starting|spanning`) are written out as `Literal[...]` instead of being built from `TASK_STATUSES`, `EVENT_STATUSES`, `RECURRENCE_FREQUENCIES`, and the request builder's choices. These aren't rules, since the service still validates every value, but they can drift.
- Fix: build the literals from the domain constants (for example `Literal[*TASK_STATUSES]`), or add a test that the two match.
