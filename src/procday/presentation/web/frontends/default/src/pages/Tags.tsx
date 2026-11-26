import { Check, Pencil, Tag, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { tags as tagApi } from "../api/client";
import { useMutate, useTags } from "../api/hooks";
import { useToast } from "../components/Toast";
import { EmptyState, IconButton, PageHeader, Skeleton } from "../components/ui";
import { plural } from "../lib/format";

function TagRow({ name, count }: { name: string; count: number }) {
  const mutate = useMutate();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(name);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const next = draft.trim().toLowerCase();
    if (!next || next === name) return setEditing(false);
    const result = await mutate(() => tagApi.rename(name, next));
    if (result) {
      toast.success(`Renamed #${name} to #${next} on ${plural(result.renamed, "item")}`);
      setEditing(false);
    }
  };

  return (
    <li className="flex items-center gap-3 px-4 py-2.5">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-zinc-100 text-zinc-400 dark:bg-zinc-800">
        <Tag className="size-4" />
      </span>
      {editing ? (
        <form onSubmit={save} className="flex flex-1 items-center gap-1">
          <input
            autoFocus
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && (setDraft(name), setEditing(false))}
            aria-label={`New name for ${name}`}
            className="field !py-1.5"
          />
          <IconButton icon={Check} label="Save" type="submit" />
          <IconButton icon={X} label="Cancel" onClick={() => (setDraft(name), setEditing(false))} />
        </form>
      ) : (
        <>
          <span className="flex-1 truncate text-[15px] font-medium">#{name}</span>
          <span className="text-[13px] text-zinc-500 tabular-nums">{plural(count, "item")}</span>
          <IconButton icon={Pencil} label={`Rename ${name}`} onClick={() => setEditing(true)} />
        </>
      )}
    </li>
  );
}

export function TagsPage() {
  const { data, isPending } = useTags();
  return (
    <>
      <PageHeader title="Tags" subtitle="Rename a tag to update every item that uses it." />
      <div className="card overflow-hidden">
        {isPending ? (
          <Skeleton rows={4} />
        ) : !data?.length ? (
          <EmptyState icon={Tag} title="No tags yet" hint="Tags you add to tasks, events, reminders, and records show up here." />
        ) : (
          <ul className="divide-y divide-zinc-950/5 dark:divide-white/5">
            {data.map((t) => <TagRow key={t.name} name={t.name} count={t.count} />)}
          </ul>
        )}
      </div>
    </>
  );
}
