import { X } from "lucide-react";
import { useId, useState, type KeyboardEvent } from "react";
import { useTags } from "../api/hooks";

// Only tidies typing; the service normalizes tags (case, length) when the item is saved.
const clean = (text: string) => text.trim().replace(/^#/, "");

/** Tags as chips: Enter or comma adds one, Backspace on an empty input removes the last. */
export function TagInput({ value, onChange }: { value: string[]; onChange: (tags: string[]) => void }) {
  const [draft, setDraft] = useState("");
  const listId = useId();
  const { data: known = [] } = useTags();

  const add = (text: string) => {
    const tag = clean(text);
    if (tag && !value.includes(tag)) onChange([...value, tag]);
    setDraft("");
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") {
      if (draft.trim()) {
        event.preventDefault();
        add(draft);
      }
    } else if (event.key === "Backspace" && !draft && value.length) {
      onChange(value.slice(0, -1));
    }
  };

  return (
    <div className="field flex min-h-11 flex-wrap items-center gap-1.5 !py-2 focus-within:ring-2 focus-within:ring-indigo-500">
      {value.map((tag) => (
        <span key={tag} className="inline-flex items-center gap-1 rounded-lg bg-zinc-100 py-0.5 pr-1 pl-2 text-[13px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
          #{tag}
          <button type="button" aria-label={`Remove ${tag}`} onClick={() => onChange(value.filter((t) => t !== tag))} className="rounded p-0.5 text-zinc-400 hover:bg-zinc-200 hover:text-zinc-700 dark:hover:bg-zinc-700">
            <X className="size-3" strokeWidth={2.5} />
          </button>
        </span>
      ))}
      <input
        value={draft}
        list={listId}
        onChange={(event) => (event.target.value.endsWith(",") ? add(event.target.value.slice(0, -1)) : setDraft(event.target.value))}
        onKeyDown={onKeyDown}
        onBlur={() => draft.trim() && add(draft)}
        placeholder={value.length ? "" : "Add tags…"}
        className="min-w-24 flex-1 bg-transparent py-0.5 text-[15px] outline-none placeholder:text-zinc-400 dark:placeholder:text-zinc-500"
      />
      <datalist id={listId}>
        {known.filter((t) => !value.includes(t.name)).map((t) => (
          <option key={t.name} value={t.name} />
        ))}
      </datalist>
    </div>
  );
}
