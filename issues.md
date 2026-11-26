# Issues

## Web app: business logic still in the default frontend

The web app should only present; sorting, filtering, classification, and rules belong to the service. The backend now provides everything below (see [docs/webapp.md](docs/webapp.md)), but [frontends/default/src/](src/procday/presentation/web/frontends/default/src/) still computes these itself. Each item is a frontend switch-over unless marked otherwise.

### High

**W1. Overdue and date buckets computed in the UI**
- Where: [pages/Tasks.tsx:28-42](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L28-L42), [components/items.tsx:33](src/procday/presentation/web/frontends/default/src/components/items.tsx#L33)
- To do: use the `overdue` flag, and bucket by `days_to_start` / `days_to_end` instead of comparing dates.

**W2. Event "finished" hard-coded in the UI**
- Where: [components/items.tsx:112](src/procday/presentation/web/frontends/default/src/components/items.tsx#L112)
- To do: use the `finished` flag instead of checking statuses.

**W3. Task ordering re-implemented**
- Where: [pages/Tasks.tsx:16-18, 41](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L16-L41)
- To do: request `order=priority` when the toggle is on, and keep the server order within each group.

### Medium

**W4. Today's agenda re-sorted by time**
- Where: [pages/Today.tsx:22](src/procday/presentation/web/frontends/default/src/pages/Today.tsx#L22)
- To do: drop the client sort; the agenda now arrives ordered by date and time.

**W5. Calendar works out which days an event covers**
- Where: [pages/Calendar.tsx:10-11, 26](src/procday/presentation/web/frontends/default/src/pages/Calendar.tsx#L10-L26)
- To do: use `GET /api/reports/daily-agenda` instead of `covers()` and the client sort.

**W6. Completed tasks filtered and sorted in the UI**
- Where: [pages/Tasks.tsx:32, 54](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L32-L54)
- To do: fetch them with `status=completed&order=completion`.

**W7. Reminders re-sorted in the UI**
- Where: [pages/Reminders.tsx:17-18](src/procday/presentation/web/frontends/default/src/pages/Reminders.tsx#L17-L18)
- To do: drop the client sort; reminders now arrive open first, then by date and time.

**W8. Records and tag totals re-sorted in the UI**
- Where: [pages/Records.tsx:23, 33](src/procday/presentation/web/frontends/default/src/pages/Records.tsx#L23-L33)
- To do: pass `order=newest` for entries, and drop the tag-total sort (already sorted by total).

### Low

**W9. Defaults and validation copied from the service**
- Where: tag normalization in [components/TagInput.tsx:5](src/procday/presentation/web/frontends/default/src/components/TagInput.tsx#L5) and [pages/Tags.tsx:17](src/procday/presentation/web/frontends/default/src/pages/Tags.tsx#L17); priority 4 in [editors/TaskEditor.tsx:19](src/procday/presentation/web/frontends/default/src/editors/TaskEditor.tsx#L19); record date and number check in [editors/RecordEditor.tsx:22, 33](src/procday/presentation/web/frontends/default/src/editors/RecordEditor.tsx#L22-L33); recurrence needs a date in the task and event editors.
- To do: send priority only when the user changes it, and keep client checks as hints only. Then switch the type generator to `openapi-typescript --default-non-nullable false`, so priority and record class can become real `default`s in the contract (backend: change their `Field(None, description=…)` in [api/schemas.py](src/procday/presentation/web/api/schemas.py) to defaults).

**W10. Counts and percentages computed in the UI**
- Where: [pages/Today.tsx:23-25](src/procday/presentation/web/frontends/default/src/pages/Today.tsx#L23-L25), [pages/Review.tsx:11](src/procday/presentation/web/frontends/default/src/pages/Review.tsx#L11)
- To do: count rows by the `finished` flag, and show `completion_rate` from the weekly summary.

**W11. Policy windows in the UI**
- Where: [pages/Tasks.tsx:49](src/procday/presentation/web/frontends/default/src/pages/Tasks.tsx#L49) (14 days back, 60 ahead), [editors/RecordEditor.tsx:15-16](src/procday/presentation/web/frontends/default/src/editors/RecordEditor.tsx#L15-L16) (units from the last 180 days), [lib/dates.ts:21](src/procday/presentation/web/frontends/default/src/lib/dates.ts#L21) (weeks start Monday)
- To do: get unit suggestions from `GET /api/units`.
- Open in the backend too: listing tasks stores recurring occurrences, so the UI's 60-day window decides how many rows get stored. Give the task list a service-side default window, and let the UI stop choosing one.
