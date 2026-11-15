
[x] add completion time to Task
[x] update user story: task only have status, priority default 4

[ ] Writes are not atomic
[x] Error contract mismatch
[x] N+1 queries
[ ] Full-table scans in Python
[x] Clock calls are scattered

Notes:
- Full-table scans, still open: `weekly_summary` (`list_by_user`), `list_tags`, and `_user_records` (type-scoped, not date-scoped). Date-range queries (`list_records`, `list_starting_between`, `list_spanning`) now filter in SQL.
