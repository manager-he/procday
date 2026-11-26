import { ChevronRight, ListTodo, Plus } from "lucide-react";
import { useMemo, useState } from "react";
import type { Task } from "../api/client";
import { useTasks } from "../api/hooks";
import { List, TaskRow } from "../components/items";
import { QuickAdd } from "../components/QuickAdd";
import { Button, cx, EmptyState, PageHeader, SectionTitle, Skeleton, Toggle } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { addDays, today } from "../lib/dates";
import { plural } from "../lib/format";

type Group = { key: string; label: string; tone?: string; tasks: Task[] };

const dateOf = (task: Task) => task.target_date ?? task.ddl_date;
const timeOf = (task: Task) => (task.target_date ? task.target_time : task.ddl_time) ?? "99";

function byDate(a: Task, b: Task) {
  return (dateOf(a) ?? "9999").localeCompare(dateOf(b) ?? "9999") || timeOf(a).localeCompare(timeOf(b));
}

function group(tasks: Task[], now: string, byPriority: boolean): Group[] {
  const groups: Group[] = [
    { key: "overdue", label: "Overdue", tone: "!text-rose-600 dark:!text-rose-400", tasks: [] },
    { key: "today", label: "Today", tasks: [] },
    { key: "tomorrow", label: "Tomorrow", tasks: [] },
    { key: "week", label: "Next 7 days", tasks: [] },
    { key: "later", label: "Later", tasks: [] },
    { key: "someday", label: "Someday", tasks: [] },
  ];
  const at = (key: string) => groups.find((g) => g.key === key)!.tasks;
  for (const task of tasks) {
    if (task.status === "completed") continue;
    const date = dateOf(task);
    if (!date) at("someday").push(task);
    else if (date < now) at("overdue").push(task);
    else if (date === now) at("today").push(task);
    else if (date === addDays(now, 1)) at("tomorrow").push(task);
    else if (date <= addDays(now, 7)) at("week").push(task);
    else at("later").push(task);
  }
  const order = byPriority ? (a: Task, b: Task) => a.priority - b.priority || byDate(a, b) : byDate;
  return groups.filter((g) => g.tasks.length).map((g) => ({ ...g, tasks: g.tasks.sort(order) }));
}

export function TasksPage() {
  const now = today();
  const [byPriority, setByPriority] = useState(false);
  const [showCompleted, setShowCompleted] = useState(false);
  const { data, isPending } = useTasks({ start: addDays(now, -14), end: addDays(now, 60), include_undated: true });
  const edit = useEditor();
  useNewShortcut(() => edit({ kind: "task" }));

  const groups = useMemo(() => group(data ?? [], now, byPriority), [data, now, byPriority]);
  const completed = (data ?? []).filter((t) => t.status === "completed").sort((a, b) => (b.completed_at ?? "").localeCompare(a.completed_at ?? ""));
  const open = (data?.length ?? 0) - completed.length;

  return (
    <>
      <PageHeader
        title="Tasks"
        subtitle={data ? `${plural(open, "open task")}` : " "}
        actions={
          <>
            <Toggle checked={byPriority} onChange={setByPriority} label="Sort by priority" />
            <Button variant="primary" icon={Plus} onClick={() => edit({ kind: "task" })}>New task</Button>
          </>
        }
      />
      <div className="mb-8"><QuickAdd placeholder="Add a task…" /></div>

      {isPending ? (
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
                Completed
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
