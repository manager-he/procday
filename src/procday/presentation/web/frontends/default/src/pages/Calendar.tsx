import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";
import type { AgendaEntry } from "../api/client";
import { useDailyAgenda } from "../api/hooks";
import { EventRow, List, TaskRow } from "../components/items";
import { Button, cx, IconButton, PageHeader, Skeleton } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { addDays, dayOfMonth, formatDay, formatLongDay, formatWeek, formatWeekday, startOfWeek, today, weekDays } from "../lib/dates";

const RELATIVE = ["Today", "Tomorrow", "Yesterday"];

function Entry({ entry }: { entry: AgendaEntry }) {
  return entry.kind === "task" ? <TaskRow task={entry} showDate={false} /> : <EventRow event={entry} />;
}

export function CalendarPage() {
  const now = today();
  // The calendar shows Monday-to-Sunday weeks; what falls on each day comes from the service.
  const [monday, setMonday] = useState(() => startOfWeek(now));
  const days = weekDays(monday);
  const { data, isPending } = useDailyAgenda(days[0], days[6]);
  const edit = useEditor();
  useNewShortcut(() => edit({ kind: "event", defaults: { begin_date: now } }));

  const jump = (day: string) => document.getElementById(`day-${day}`)?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <>
      <PageHeader
        title="Calendar"
        subtitle={formatWeek(monday)}
        actions={
          <>
            <div className="flex items-center">
              <IconButton icon={ChevronLeft} label="Previous week" onClick={() => setMonday(addDays(monday, -7))} />
              <Button size="sm" variant="ghost" onClick={() => setMonday(startOfWeek(now))}>Today</Button>
              <IconButton icon={ChevronRight} label="Next week" onClick={() => setMonday(addDays(monday, 7))} />
            </div>
            <Button variant="primary" icon={Plus} onClick={() => edit({ kind: "event", defaults: { begin_date: days.includes(now) ? now : monday } })}>
              New event
            </Button>
          </>
        }
      />

      <div className="card mb-8 grid grid-cols-7 gap-1 p-2">
        {(data ?? days.map((day) => ({ day, entries: [] }))).map(({ day, entries }) => {
          const isToday = day === now;
          return (
            <button
              key={day}
              type="button"
              onClick={() => jump(day)}
              className={cx(
                "flex flex-col items-center gap-1 rounded-xl py-2 transition",
                isToday ? "bg-indigo-600 text-white shadow-sm shadow-indigo-600/30" : "hover:bg-zinc-100 dark:hover:bg-white/5",
              )}
            >
              <span className={cx("text-[11px] font-medium tracking-wide uppercase", isToday ? "text-indigo-100" : "text-zinc-400")}>{formatWeekday(day)}</span>
              <span className="text-lg font-semibold tabular-nums">{dayOfMonth(day)}</span>
              <span className={cx("size-1.5 rounded-full", entries.length ? (isToday ? "bg-white" : "bg-sky-500") : "bg-transparent")} />
            </button>
          );
        })}
      </div>

      {isPending || !data ? (
        <div className="card"><Skeleton rows={4} /></div>
      ) : (
        <div className="space-y-6">
          {data.map(({ day, entries }) => (
            <section key={day} id={`day-${day}`} className="scroll-mt-24">
              <div className="mb-2 flex items-baseline justify-between px-1">
                <h2 className={cx("text-sm font-semibold", day === now ? "text-indigo-600 dark:text-indigo-400" : "text-zinc-800 dark:text-zinc-200")}>
                  {formatLongDay(day)}
                  {RELATIVE.includes(formatDay(day)) && <span className="ml-2 font-normal text-zinc-400">{formatDay(day)}</span>}
                </h2>
                <button type="button" onClick={() => edit({ kind: "event", defaults: { begin_date: day } })} className="text-[13px] font-medium text-zinc-400 transition hover:text-indigo-600 dark:hover:text-indigo-400">
                  + Add
                </button>
              </div>
              {entries.length ? (
                <List>{entries.map((entry) => <Entry key={`${entry.kind}-${entry.id}`} entry={entry} />)}</List>
              ) : (
                <div className="rounded-2xl border border-dashed border-zinc-200 px-4 py-3 text-[13px] text-zinc-400 dark:border-zinc-800 dark:text-zinc-500">Nothing planned</div>
              )}
            </section>
          ))}
        </div>
      )}
    </>
  );
}
