# Issues

Each entry found by a test names that test. Known-issue tests are strict xfails (see [docs/testing.md](docs/testing.md#known-issue-tests)): when a fix makes one pass, remove its marker and this entry together.

Severity: **High** can lose or expose data without the user's doing; **Medium** lets bad input crash a call or corrupt stored data; **Low** is hardening or a narrow edge.

## Two programs on one database can still duplicate recurring occurrences

**Low.** `Service` runs one call at a time, which stops the web app's threads from storing the same recurring occurrence twice. The lock is per process, so the console and the web app listing the same window at the same instant on one database file could still both store it. A unique index cannot fix this, because moving an occurrence onto another series date deliberately leaves two items on that date. Fix if it ever matters: start materializing transactions with SQLite's `BEGIN IMMEDIATE`, so the read and the insert hold the write lock together.

## Front ends still compute week and month defaults themselves

**Low.** The service owns "today", but not the calendar periods built on it, so each front end works them out: the default web frontend's Calendar starts weeks on Monday (`startOfWeek` in `lib/dates.ts`), and the console's monthly overview defaults to the month before `service.today()` (`_last_month` in `flows/summary.py`). The weekly summary already decides the week inside the service, so a front end that picks another start day would disagree with it. Fix (service change): let `MONTHLY_OVERVIEW` default `year`/`month`, and expose the week containing a date (for example `week_start`/`week_end` on the daily agenda, or a `WEEK` report), then have the front ends use them. The anime frontend avoids the question by showing seven days from today.

