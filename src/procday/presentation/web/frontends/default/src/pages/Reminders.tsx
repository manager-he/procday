import { Bell, Plus } from "lucide-react";
import { useState } from "react";
import { useReminders, useTags } from "../api/hooks";
import { List, ReminderRow } from "../components/items";
import { Button, cx, EmptyState, PageHeader, Skeleton, Toggle } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { plural } from "../lib/format";

export function RemindersPage() {
  const [tag, setTag] = useState<string | null>(null);
  const [showFinished, setShowFinished] = useState(false);
  const { data, isPending } = useReminders({ include_finished: showFinished, tag: tag ?? undefined });
  const { data: tagCounts = [] } = useTags("reminder");
  const edit = useEditor();
  useNewShortcut(() => edit({ kind: "reminder", defaults: tag ? { tags: [tag] } : undefined }));

  const items = [...(data ?? [])].sort((a, b) => Number(a.status === "completed") - Number(b.status === "completed"));
  const open = items.filter((r) => r.status !== "completed").length;

  const chip = (label: string, active: boolean, onClick: () => void) => (
    <button
      key={label}
      type="button"
      onClick={onClick}
      className={cx(
        "rounded-full px-3 py-1 text-[13px] font-medium transition",
        active ? "bg-zinc-900 text-white dark:bg-white dark:text-zinc-900" : "bg-white text-zinc-600 ring-1 ring-zinc-950/10 hover:bg-zinc-50 dark:bg-zinc-900 dark:text-zinc-300 dark:ring-white/10 dark:hover:bg-zinc-800",
      )}
    >
      {label}
    </button>
  );

  return (
    <>
      <PageHeader
        title="Reminders"
        subtitle={data ? plural(open, "open reminder") : " "}
        actions={<Button variant="primary" icon={Plus} onClick={() => edit({ kind: "reminder", defaults: tag ? { tags: [tag] } : undefined })}>New reminder</Button>}
      />
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-2">
          {chip("All", tag === null, () => setTag(null))}
          {tagCounts.map((t) => chip(`#${t.name}`, tag === t.name, () => setTag(tag === t.name ? null : t.name)))}
        </div>
        <Toggle checked={showFinished} onChange={setShowFinished} label="Show finished" />
      </div>
      {isPending ? (
        <div className="card"><Skeleton rows={4} /></div>
      ) : items.length === 0 ? (
        <div className="card"><EmptyState icon={Bell} title={tag ? `Nothing tagged #${tag}` : "No reminders"} hint="Jot something down for later." /></div>
      ) : (
        <List>{items.map((r) => <ReminderRow key={r.id} reminder={r} />)}</List>
      )}
    </>
  );
}
