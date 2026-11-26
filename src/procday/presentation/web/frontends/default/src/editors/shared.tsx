import { Repeat } from "lucide-react";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import type { Recurrence } from "../api/client";
import { Modal } from "../components/Modal";
import { Button, Field, Input, Segmented, Select } from "../components/ui";

/** Dialog + form + footer (Delete with inline confirmation, Cancel, Save) shared by every editor. */
export function EditorShell({ title, onClose, onSave, onDelete, saveLabel = "Save", children }: {
  title: string;
  onClose: () => void;
  onSave: () => Promise<void>;
  onDelete?: () => Promise<void>;
  saveLabel?: string;
  children: ReactNode;
}) {
  const formId = useId();
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    try {
      await work();
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!busy) run(onSave);
  };

  const footer = (
    <>
      {onDelete &&
        (confirming ? (
          <span className="flex items-center gap-1 text-sm text-zinc-600 dark:text-zinc-400">
            Delete?
            <Button size="sm" variant="danger" disabled={busy} onClick={() => run(onDelete)}>Yes</Button>
            <Button size="sm" variant="ghost" onClick={() => setConfirming(false)}>No</Button>
          </span>
        ) : (
          <Button size="sm" variant="danger" onClick={() => setConfirming(true)}>Delete</Button>
        ))}
      <span className="flex-1" />
      <Button variant="ghost" onClick={onClose}>Cancel</Button>
      <Button variant="primary" type="submit" form={formId} disabled={busy}>{saveLabel}</Button>
    </>
  );

  return (
    <Modal title={title} onClose={onClose} footer={footer}>
      <form id={formId} onSubmit={submit} className="space-y-4">
        {children}
      </form>
    </Modal>
  );
}

export function Row({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-2 gap-3">{children}</div>;
}

export function TitleInput({ value, onChange, placeholder }: { value: string; onChange: (value: string) => void; placeholder: string }) {
  return (
    <input
      autoFocus
      required
      value={value}
      onChange={(event) => onChange(event.target.value)}
      placeholder={placeholder}
      aria-label="Title"
      className="w-full bg-transparent text-xl font-semibold tracking-tight text-zinc-900 outline-none placeholder:text-zinc-300 dark:text-white dark:placeholder:text-zinc-600"
    />
  );
}

export function SeriesNote({ children }: { children: ReactNode }) {
  return (
    <p className="flex items-start gap-2 rounded-xl bg-zinc-100/80 px-3 py-2.5 text-[13px] text-zinc-600 dark:bg-zinc-800/60 dark:text-zinc-400">
      <Repeat className="mt-0.5 size-3.5 shrink-0" />
      {children}
    </p>
  );
}

export function FormError({ children }: { children: ReactNode }) {
  return children ? <p className="text-[13px] font-medium text-rose-600 dark:text-rose-400">{children}</p> : null;
}

// Recurrence (create only).
type Frequency = NonNullable<Recurrence["frequency"]>;
export type RecurrenceState = { frequency: Frequency | ""; interval: number; ends: "never" | "on" | "after"; endDate: string; count: number };
export const noRecurrence: RecurrenceState = { frequency: "", interval: 1, ends: "never", endDate: "", count: 5 };

export function toRecurrence(state: RecurrenceState): Recurrence | undefined {
  if (!state.frequency) return undefined;
  return {
    frequency: state.frequency,
    interval: Math.max(1, state.interval || 1),
    end_date: state.ends === "on" && state.endDate ? state.endDate : null,
    max_occurrences: state.ends === "after" ? Math.max(1, state.count || 1) : null,
  };
}

const UNIT: Record<Frequency, string> = { daily: "day", weekly: "week", monthly: "month", yearly: "year" };

export function RecurrenceField({ value, onChange }: { value: RecurrenceState; onChange: (value: RecurrenceState) => void }) {
  const set = (patch: Partial<RecurrenceState>) => onChange({ ...value, ...patch });
  return (
    <div className="space-y-3">
      <Field label="Repeat">
        <Select value={value.frequency} onChange={(event) => set({ frequency: event.target.value as Frequency | "" })}>
          <option value="">Does not repeat</option>
          <option value="daily">Daily</option>
          <option value="weekly">Weekly</option>
          <option value="monthly">Monthly</option>
          <option value="yearly">Yearly</option>
        </Select>
      </Field>
      {value.frequency && (
        <div className="space-y-3 rounded-xl bg-zinc-50 p-3 ring-1 ring-zinc-950/5 dark:bg-zinc-800/40 dark:ring-white/5">
          <div className="flex items-center gap-2 text-sm text-zinc-600 dark:text-zinc-400">
            Every
            <Input type="number" min={1} value={value.interval} onChange={(event) => set({ interval: Number(event.target.value) })} className="!w-20 !py-1.5" />
            {UNIT[value.frequency]}{value.interval === 1 ? "" : "s"}
          </div>
          <Segmented
            value={value.ends}
            onChange={(ends) => set({ ends })}
            options={[
              { value: "never", label: "Never ends" },
              { value: "on", label: "Ends on" },
              { value: "after", label: "Ends after" },
            ]}
          />
          {value.ends === "on" && <Input type="date" value={value.endDate} onChange={(event) => set({ endDate: event.target.value })} required />}
          {value.ends === "after" && (
            <div className="flex items-center gap-2 text-sm text-zinc-600 dark:text-zinc-400">
              <Input type="number" min={1} value={value.count} onChange={(event) => set({ count: Number(event.target.value) })} className="!w-20 !py-1.5" />
              times
            </div>
          )}
        </div>
      )}
    </div>
  );
}
