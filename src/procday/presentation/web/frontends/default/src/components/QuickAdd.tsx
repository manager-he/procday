import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { tasks, type TaskCreate } from "../api/client";
import { useMutate } from "../api/hooks";

/** One line to add a task by title; Enter saves it. */
export function QuickAdd({ placeholder, extra }: { placeholder: string; extra?: Partial<TaskCreate> }) {
  const mutate = useMutate();
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!title.trim() || busy) return;
    setBusy(true);
    const done = await mutate(() => tasks.create({ ...extra, title: title.trim() }), "Task added");
    setBusy(false);
    if (done) setTitle("");
  };

  return (
    <form onSubmit={submit} className="card group flex items-center gap-3 px-4 py-3 transition focus-within:ring-2 focus-within:ring-indigo-500">
      <span className="flex size-[22px] shrink-0 items-center justify-center rounded-full border-[1.5px] border-dashed border-zinc-300 text-zinc-400 transition group-focus-within:border-indigo-500 group-focus-within:text-indigo-500 dark:border-zinc-600">
        <Plus className="size-3.5" strokeWidth={2.6} />
      </span>
      <input
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="flex-1 bg-transparent text-[15px] outline-none placeholder:text-zinc-400 dark:placeholder:text-zinc-500"
      />
      {title.trim() && <kbd className="hidden rounded-md bg-zinc-100 px-1.5 py-0.5 text-[11px] font-medium text-zinc-500 sm:block dark:bg-zinc-800">Enter</kbd>}
    </form>
  );
}
