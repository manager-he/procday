import { ChevronRight, ListTodo, Plus } from "lucide-react";
import { useMemo, useState } from "react";
import type { Task } from "../api/client";
import { useTasks, useWeeklySummary } from "../api/hooks";
import { List, TaskRow } from "../components/items";
import { QuickAdd } from "../components/QuickAdd";
import { Button, cx, EmptyState, PageHeader, SectionTitle, Skeleton, Toggle } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { plural } from "../lib/format";

type Group = { key: string; label: string; tone?: string; tasks: Task[] };

/** Which heading a task goes under, from the service's overdue flag and day counts. */
function groupOf(task: Task): string {
  if (task.overdue) return "overdue";
  const days = task.days_to_start ?? task.days_to_end;
  if (days === null) return "someday";
  if (days <= 0) return "today";
  if (days === 1) return "tomorrow";
  if (days <= 7) return "week";
  return "later";
}

const GROUPS: Omit<Group, "tasks">[] = [
  { key: "overdue", label: "Overdue", tone: "!text-rose-600 dark:!text-rose-400" },
  { key: "today", label: "Today" },
  { key: "tomorrow", label: "Tomorrow" },
  { key: "week", label: "Next 7 days" },
  { key: "later", label: "Later" },
  { key: "someday", label: "Someday" },
];

/** Tasks under their headings, keeping the order the service sent them in. */
function group(tasks: Task[]): Group[] {
  return GROUPS.map((g) => ({ ...g, tasks: tasks.filter((task) => groupOf(task) === g.key) })).filter((g) => g.tasks.length);
}

export function TasksPage() {
  const [byPriority, setByPriority] = useState(false);
  const [showCompleted, setShowCompleted] = useState(false);
  const open = useTasks({ status: "todo", include_undated: true, include_past_unfinished: true, order: byPriority ? "priority" : "date" });
  const week = useWeeklySummary();
  const edit = useEditor();
  useNewShortcut(() => edit({ kind: "task" }));

  const groups = useMemo(() => group(open.data ?? []), [open.data]);
  const completed = week.data?.completed_tasks ?? [];

  return (
    <>
      <PageHeader
        title="Tasks"
        subtitle={open.data ? plural(open.data.length, "open task") : " "}
        actions={
          <>
            <Toggle checked={byPriority} onChange={setByPriority} label="Sort by priority" />
            <Button variant="primary" icon={Plus} onClick={() => edit({ kind: "task" })}>New task</Button>
          </>
        }
      />
      <div className="mb-8"><QuickAdd placeholder="Add a task…" /></div>

      {open.isPending ? (
        <div className="card"><Skeleton rows={5} /></div>
      ) : groups.length === 0 && completed.length === 0 ? (
        <div className="card"><EmptyState icon={ListTodo} title="No tasks yet" hint="Add one above, or press N." /></div>
      ) : (
        <div className="space-y-8">
          {groups.length === 0 && <div className="card"><EmptyState icon={ListTodo} title="Everything is done" hint="Nice work." /></div>}
          {groups.map((g) => (
            <section key={g.key}>
              <SectionTitle count={g.tasks.length} tone={g.tone}>{g.label}</SectionTitle>
              <List>{g.tasks.map((task) => <TaskRow key={task.id} task={task} showDate={g.key !== "today"} />)}</List>
            </section>
          ))}
          {completed.length > 0 && (
            <section>
              <button type="button" onClick={() => setShowCompleted(!showCompleted)} className="mb-2 flex items-center gap-1 px-1 text-[13px] font-semibold tracking-wide text-zinc-500 uppercase hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200">
                <ChevronRight className={cx("size-4 transition", showCompleted && "rotate-90")} />
                Completed this week
                <span className="ml-1 rounded-full bg-zinc-200/70 px-1.5 text-[11px] tabular-nums dark:bg-zinc-800">{completed.length}</span>
              </button>
              {showCompleted && <List>{completed.map((task) => <TaskRow key={task.id} task={task} />)}</List>}
            </section>
          )}
        </div>
      )}
    </>
  );
}
