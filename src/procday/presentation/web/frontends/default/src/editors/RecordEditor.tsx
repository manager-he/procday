import { ChevronRight } from "lucide-react";
import { useId, useMemo, useState } from "react";
import { records, type RecordCreate, type RecordItem } from "../api/client";
import { useMutate, useRecords } from "../api/hooks";
import { TagInput } from "../components/TagInput";
import { cx, Field, Input, Textarea } from "../components/ui";
import { addDays, today } from "../lib/dates";
import { compact, orNull } from "../lib/format";
import { EditorShell, FormError, Row, TitleInput } from "./shared";

export function RecordEditor({ item, defaults, onClose }: { item?: RecordItem; defaults?: Partial<RecordCreate>; onClose: () => void }) {
  const mutate = useMutate();
  const unitsId = useId();
  const now = today();
  const { data: recent = [] } = useRecords({ start: addDays(now, -180), end: now });
  const units = useMemo(() => [...new Set(recent.map((r) => r.unit))], [recent]);

  const [form, setForm] = useState({
    title: item?.title ?? defaults?.title ?? "",
    value: item ? String(item.value) : "",
    unit: item?.unit ?? defaults?.unit ?? "",
    record_date: item?.record_date ?? defaults?.record_date ?? now,
    tags: item?.tags ?? defaults?.tags ?? [],
    description: item?.description ?? "",
    record_class: item?.record_class ?? "",
  });
  const [more, setMore] = useState(Boolean(item?.description));
  const [error, setError] = useState("");
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));

  const save = async () => {
    const value = Number(form.value);
    if (form.value.trim() === "" || !Number.isFinite(value)) return setError("Enter a number for the value.");
    const fields = {
      title: form.title.trim(),
      value,
      unit: form.unit.trim(),
      record_date: form.record_date || null,
      tags: form.tags,
      description: orNull(form.description),
      record_class: orNull(form.record_class),
    };
    const done = item
      ? await mutate(() => records.update(item.id, fields), "Record saved")
      : await mutate(() => records.create(compact(fields)), "Record added");
    if (done) onClose();
  };

  const remove = item ? async () => void ((await mutate(() => records.remove(item.id), "Record deleted")) && onClose()) : undefined;

  return (
    <EditorShell title={item ? "Edit record" : "New record"} onClose={onClose} onSave={save} onDelete={remove} saveLabel={item ? "Save" : "Add record"}>
      <TitleInput value={form.title} onChange={(title) => set({ title })} placeholder="What happened?" />
      <Row>
        <Field label="Value">
          <Input required inputMode="decimal" value={form.value} onChange={(event) => set({ value: event.target.value })} placeholder="0" className="tabular-nums" />
        </Field>
        <Field label="Unit">
          <Input required list={unitsId} value={form.unit} onChange={(event) => set({ unit: event.target.value })} placeholder="USD, minutes…" />
          <datalist id={unitsId}>{units.map((u) => <option key={u} value={u} />)}</datalist>
        </Field>
      </Row>
      <Field label="Date"><Input type="date" value={form.record_date} onChange={(event) => set({ record_date: event.target.value })} /></Field>
      <Field label="Tags"><TagInput value={form.tags} onChange={(tags) => set({ tags })} /></Field>
      <button type="button" onClick={() => setMore(!more)} className="flex items-center gap-1 text-[13px] font-medium text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200">
        <ChevronRight className={cx("size-4 transition", more && "rotate-90")} /> More
      </button>
      {more && (
        <div className="space-y-4">
          <Textarea value={form.description} onChange={(event) => set({ description: event.target.value })} placeholder="Notes" rows={2} />
          <Field label="Record class" hint="Defaults to “daily record”.">
            <Input value={form.record_class} onChange={(event) => set({ record_class: event.target.value })} placeholder="daily record" />
          </Field>
        </div>
      )}
      <FormError>{error}</FormError>
    </EditorShell>
  );
}
