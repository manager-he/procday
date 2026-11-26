import type { ReactNode } from "react";
import { CalendarDays, Clock, Flag, Link2, MapPin, Repeat } from "lucide-react";
import { events, reminders, tasks, type CalendarEvent, type EventStatus, type Reminder, type Task } from "../api/client";
import { useMutate } from "../api/hooks";
import { useEditor } from "../editors/EditorHost";
import { EVENT_STATUSES } from "../editors/EventEditor";
import { formatDay, formatDayInline, formatMonthDay, formatTime, today } from "../lib/dates";
import { CheckCircle, cx, Meta, PriorityFlag, TagChip } from "./ui";

const rowClass =
  "group flex w-full cursor-pointer items-start gap-3 px-4 py-3 text-left transition hover:bg-zinc-50 focus-visible:bg-zinc-50 focus-visible:outline-none dark:hover:bg-white/[0.03] dark:focus-visible:bg-white/[0.03]";

function Title({ done, children }: { done: boolean; children: string }) {
  return (
    <span className={cx("text-[15px] leading-snug font-medium", done ? "text-zinc-400 line-through decoration-zinc-300 dark:text-zinc-500 dark:decoration-zinc-600" : "text-zinc-900 dark:text-zinc-100")}>
      {children}
    </span>
  );
}

function Description({ text }: { text?: string | null }) {
  return text ? <p className="mt-0.5 line-clamp-1 text-[13px] text-zinc-500 dark:text-zinc-400">{text}</p> : null;
}

function Tags({ tags }: { tags: string[] }) {
  return <>{tags.map((tag) => <TagChip key={tag} name={tag} />)}</>;
}

export function TaskRow({ task, showDate = true }: { task: Task; showDate?: boolean }) {
  const mutate = useMutate();
  const edit = useEditor();
  const done = task.status === "completed";
  const overdue = !done && task.ddl_date !== null && task.ddl_date < today();

  const toggle = () =>
    mutate(() => tasks.update(task.id, { status: done ? "todo" : "completed" }), done ? "Task reopened" : "Task completed");

  const meta = [
    showDate && task.target_date && (
      <Meta key="date" icon={CalendarDays}>
        {formatDay(task.target_date)}
        {task.target_time && ` · ${formatTime(task.target_time)}`}
      </Meta>
    ),
    !showDate && task.target_time && <Meta key="time" icon={Clock}>{formatTime(task.target_time)}</Meta>,
    task.ddl_date && (
      <Meta key="ddl" icon={Flag} className={cx(overdue && "!text-rose-600 dark:!text-rose-400")}>
        Due {formatDayInline(task.ddl_date)}
        {task.ddl_time && ` ${formatTime(task.ddl_time)}`}
      </Meta>
    ),
    task.recurrence_id != null && <Meta key="repeat" icon={Repeat}>Repeats</Meta>,
  ].filter(Boolean);

  return (
    <div role="button" tabIndex={0} className={rowClass} onClick={() => edit({ kind: "task", item: task })} onKeyDown={(e) => e.key === "Enter" && edit({ kind: "task", item: task })}>
      <CheckCircle checked={done} onChange={toggle} label={done ? "Reopen task" : "Complete task"} />
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-3">
          <Title done={done}>{task.title}</Title>
          {!done && <PriorityFlag priority={task.priority} />}
        </div>
        <Description text={task.description} />
        {(meta.length > 0 || task.tags.length > 0) && (
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1.5">
            {meta}
            <Tags tags={task.tags} />
          </div>
        )}
      </div>
    </div>
  );
}

const STATUS_STYLE: Record<string, string> = {
  todo: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
  "in progress": "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300",
  completed: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  missed: "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300",
};

export function eventTimeLabel(event: CalendarEvent): string {
  const start = formatTime(event.begin_time);
  const end = formatTime(event.end_time);
  const multiDay = event.end_date && event.begin_date && event.end_date !== event.begin_date;
  if (multiDay) {
    const from = `${formatMonthDay(event.begin_date!)}${start ? ` ${start}` : ""}`;
    const to = `${formatMonthDay(event.end_date!)}${end ? ` ${end}` : ""}`;
    return `${from} – ${to}`;
  }
  if (start && end) return `${start} – ${end}`;
  return start || "All day";
}

export function EventStatusMenu({ event }: { event: CalendarEvent }) {
  const mutate = useMutate();
  return (
    <select
      aria-label="Event status"
      value={event.status}
      onClick={(e) => e.stopPropagation()}
      onChange={(e) => mutate(() => events.update(event.id, { status: e.target.value as EventStatus }), "Status updated")}
      className={cx("cursor-pointer appearance-none rounded-full border-0 px-2.5 py-0.5 text-xs font-semibold outline-none focus-visible:ring-2 focus-visible:ring-indigo-500", STATUS_STYLE[event.status])}
    >
      {EVENT_STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
    </select>
  );
}

export function EventRow({ event }: { event: CalendarEvent }) {
  const edit = useEditor();
  const finished = event.status === "completed" || event.status === "missed";
  return (
    <div role="button" tabIndex={0} className={rowClass} onClick={() => edit({ kind: "event", item: event })} onKeyDown={(e) => e.key === "Enter" && edit({ kind: "event", item: event })}>
      <span className={cx("mt-1 h-9 w-1 shrink-0 rounded-full", finished ? "bg-zinc-300 dark:bg-zinc-700" : "bg-sky-500")} />
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-3">
          <Title done={finished}>{event.title}</Title>
          <EventStatusMenu event={event} />
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <Meta icon={Clock}>{eventTimeLabel(event)}</Meta>
          {event.location && <Meta icon={MapPin}>{event.location}</Meta>}
          {event.link && (
            <a href={event.link} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()} className="inline-flex items-center gap-1 text-xs font-medium text-sky-600 hover:underline dark:text-sky-400">
              <Link2 className="size-3.5" /> Link
            </a>
          )}
          {event.recurrence_id != null && <Meta icon={Repeat}>Repeats</Meta>}
          <Tags tags={event.tags} />
        </div>
        <Description text={event.description} />
      </div>
    </div>
  );
}

export function ReminderRow({ reminder }: { reminder: Reminder }) {
  const mutate = useMutate();
  const edit = useEditor();
  const done = reminder.status === "completed";
  const toggle = () =>
    mutate(() => reminders.update(reminder.id, { status: done ? "todo" : "completed" }), done ? "Reminder reopened" : "Reminder finished");
  return (
    <div role="button" tabIndex={0} className={rowClass} onClick={() => edit({ kind: "reminder", item: reminder })} onKeyDown={(e) => e.key === "Enter" && edit({ kind: "reminder", item: reminder })}>
      <CheckCircle checked={done} onChange={toggle} kind="reminder" label={done ? "Reopen reminder" : "Finish reminder"} />
      <div className="min-w-0 flex-1">
        <Title done={done}>{reminder.title}</Title>
        <Description text={reminder.description} />
        {(reminder.begin_date || reminder.tags.length > 0) && (
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1.5">
            {reminder.begin_date && (
              <Meta icon={CalendarDays}>
                {formatDay(reminder.begin_date)}
                {reminder.begin_time && ` · ${formatTime(reminder.begin_time)}`}
              </Meta>
            )}
            <Tags tags={reminder.tags} />
          </div>
        )}
      </div>
    </div>
  );
}

/** A card holding rows separated by hairlines. */
export function List({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cx("card divide-y divide-zinc-950/5 overflow-hidden dark:divide-white/5", className)}>{children}</div>;
}
