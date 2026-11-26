import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";
import type { CalendarEvent } from "../api/client";
import { useEvents } from "../api/hooks";
import { EventRow, List } from "../components/items";
import { Button, cx, IconButton, PageHeader, Skeleton } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { addDays, dayOfMonth, formatDay, formatLongDay, formatWeek, formatWeekday, startOfWeek, today, weekDays } from "../lib/dates";

const covers = (event: CalendarEvent, day: string) =>
  event.begin_date !== null && event.begin_date <= day && day <= (event.end_date ?? event.begin_date);

const RELATIVE = ["Today", "Tomorrow", "Yesterday"];

const startTime = (event: CalendarEvent) => event.begin_time ?? "";

export function CalendarPage() {
  const now = today();
  const [monday, setMonday] = useState(() => startOfWeek(now));
  const days = weekDays(monday);
  const { data, isPending } = useEvents({ start: days[0], end: days[6], match: "spanning" });
  const edit = useEditor();
  useNewShortcut(() => edit({ kind: "event", defaults: { begin_date: now } }));

  const onDay = (day: string) =>
    (data ?? []).filter((event) => covers(event, day)).sort((a, b) => startTime(a).localeCompare(startTime(b)));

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
            <Button variant="primary" icon={Plus} onClick={() => edit({ kind: "event", defaults: { begin_date: monday <= now && now <= days[6] ? now : monday } })}>
              New event
            </Button>
          </>
        }
      />

      <div className="card mb-8 grid grid-cols-7 gap-1 p-2">
        {days.map((day) => {
          const isToday = day === now;
          const busy = onDay(day).length > 0;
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
              <span className={cx("size-1.5 rounded-full", busy ? (isToday ? "bg-white" : "bg-sky-500") : "bg-transparent")} />
            </button>
          );
        })}
      </div>

      {isPending ? (
        <div className="card"><Skeleton rows={4} /></div>
      ) : (
        <div className="space-y-6">
          {days.map((day) => {
            const list = onDay(day);
            return (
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
                {list.length ? (
                  <List>{list.map((event) => <EventRow key={event.id} event={event} />)}</List>
                ) : (
                  <div className="rounded-2xl border border-dashed border-zinc-200 px-4 py-3 text-[13px] text-zinc-400 dark:border-zinc-800 dark:text-zinc-500">No events</div>
                )}
              </section>
            );
          })}
        </div>
      )}
    </>
  );
}
