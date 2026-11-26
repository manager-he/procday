import { Bell, CalendarDays, CircleCheck, Coffee, Flag, Plus } from "lucide-react";
import type { AgendaEntry, CalendarEvent, Task } from "../api/client";
import { useAgenda, useReminders, useTasks, useUser } from "../api/hooks";
import { EventRow, List, ReminderRow, TaskRow } from "../components/items";
import { QuickAdd } from "../components/QuickAdd";
import { Button, EmptyState, PageHeader, SectionTitle, Skeleton, StatCard } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { formatLongDay, formatTime, greeting, today } from "../lib/dates";
import { Link } from "../lib/router";

/** The time shown beside a schedule entry. */
const timeOf = (entry: AgendaEntry) => (entry.kind === "task" ? entry.target_time : entry.begin_time) ?? "";

export function TodayPage() {
  const now = today();
  const { data: user } = useUser();
  const agenda = useAgenda(now, now);
  const due = useTasks({ days: 0, by: "deadline" });
  const openReminders = useReminders({});
  const edit = useEditor();
  useNewShortcut(() => edit({ kind: "task", defaults: { target_date: now } }));

  const entries = agenda.data ?? []; // already in date and time order
  const tasksLeft = entries.filter((e) => e.kind === "task" && !e.finished).length;
  const eventCount = entries.filter((e) => e.kind === "event").length;
  // Tasks due today that are not already in today's schedule.
  const dueToday = (due.data ?? []).filter((t) => t.days_to_start !== 0);

  return (
    <>
      <PageHeader
        title={`${greeting()}${user ? `, ${user.name.split(" ")[0]}` : ""}`}
        subtitle={formatLongDay(now)}
        actions={
          <>
            <Button icon={CalendarDays} onClick={() => edit({ kind: "event", defaults: { begin_date: now } })}>Event</Button>
            <Button variant="primary" icon={Plus} onClick={() => edit({ kind: "task", defaults: { target_date: now } })}>New task</Button>
          </>
        }
      />

      <div className="mb-8 grid grid-cols-3 gap-2 sm:gap-3">
        <StatCard kind="task" icon={CircleCheck} label="Tasks left today" value={agenda.data ? tasksLeft : "–"} />
        <StatCard kind="event" icon={CalendarDays} label="Events today" value={agenda.data ? eventCount : "–"} />
        <StatCard kind="reminder" icon={Bell} label="Open reminders" value={openReminders.data?.length ?? "–"} />
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section>
          <SectionTitle>Schedule</SectionTitle>
          <div className="mb-3">
            <QuickAdd placeholder="Add a task for today…" extra={{ target_date: now }} />
          </div>
          {agenda.isPending ? (
            <div className="card"><Skeleton rows={4} /></div>
          ) : entries.length === 0 ? (
            <div className="card"><EmptyState icon={Coffee} title="Nothing scheduled today" hint="Enjoy the space, or add something above." /></div>
          ) : (
            <ol className="relative space-y-2.5">
              {entries.map((entry) => (
                <li key={`${entry.kind}-${entry.id}`} className="flex gap-3">
                  <div className="w-14 shrink-0 pt-3.5 text-right text-xs font-medium text-zinc-400 tabular-nums sm:w-16">
                    {timeOf(entry) ? formatTime(timeOf(entry)) : "Any time"}
                  </div>
                  <List className="min-w-0 flex-1">
                    {entry.kind === "task" ? <TaskRow task={entry as Task} showDate={false} /> : <EventRow event={entry as CalendarEvent} />}
                  </List>
                </li>
              ))}
            </ol>
          )}
        </section>

        <aside className="space-y-8">
          <section>
            <SectionTitle count={dueToday.length || undefined}>Due today</SectionTitle>
            {due.isPending ? (
              <div className="card"><Skeleton rows={2} /></div>
            ) : dueToday.length === 0 ? (
              <div className="card"><EmptyState icon={Flag} title="No deadlines today" /></div>
            ) : (
              <List>{dueToday.map((task) => <TaskRow key={task.id} task={task} />)}</List>
            )}
          </section>

          <section>
            <SectionTitle action={<Link to="/reminders" className="text-[13px] font-medium text-indigo-600 hover:underline dark:text-indigo-400">See all</Link>}>
              Reminders
            </SectionTitle>
            {openReminders.isPending ? (
              <div className="card"><Skeleton rows={2} /></div>
            ) : !openReminders.data?.length ? (
              <div className="card"><EmptyState icon={Bell} title="All clear" hint="No open reminders." /></div>
            ) : (
              <List>{openReminders.data.slice(0, 5).map((r) => <ReminderRow key={r.id} reminder={r} />)}</List>
            )}
          </section>
        </aside>
      </div>
    </>
  );
}
