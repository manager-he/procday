import { useState } from "react";
import { reminders, type Reminder, type ReminderCreate } from "../api/client";
import { useMutate } from "../api/hooks";
import { TagInput } from "../components/TagInput";
import { Field, Input, Textarea } from "../components/ui";
import { inputTime } from "../lib/dates";
import { compact, orNull } from "../lib/format";
import { EditorShell, Row, TitleInput } from "./shared";

export function ReminderEditor({ item, defaults, onClose }: { item?: Reminder; defaults?: Partial<ReminderCreate>; onClose: () => void }) {
  const mutate = useMutate();
  const [form, setForm] = useState({
    title: item?.title ?? defaults?.title ?? "",
    description: item?.description ?? "",
    begin_date: item?.begin_date ?? defaults?.begin_date ?? "",
    begin_time: inputTime(item?.begin_time),
    tags: item?.tags ?? defaults?.tags ?? [],
  });
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));

  const save = async () => {
    const fields = {
      title: form.title.trim(),
      description: orNull(form.description),
      begin_date: form.begin_date || null,
      begin_time: form.begin_time || null,
      tags: form.tags,
    };
    const done = item
      ? await mutate(() => reminders.update(item.id, fields), "Reminder saved")
      : await mutate(() => reminders.create(compact(fields)), "Reminder added");
    if (done) onClose();
  };

  const remove = item ? async () => void ((await mutate(() => reminders.remove(item.id), "Reminder deleted")) && onClose()) : undefined;

  return (
    <EditorShell title={item ? "Edit reminder" : "New reminder"} onClose={onClose} onSave={save} onDelete={remove} saveLabel={item ? "Save" : "Add reminder"}>
      <TitleInput value={form.title} onChange={(title) => set({ title })} placeholder="Remember to…" />
      <Textarea value={form.description} onChange={(event) => set({ description: event.target.value })} placeholder="Notes" rows={2} />
      <Row>
        <Field label="Date"><Input type="date" value={form.begin_date} onChange={(event) => set({ begin_date: event.target.value })} /></Field>
        <Field label="Time"><Input type="time" value={form.begin_time} onChange={(event) => set({ begin_time: event.target.value })} /></Field>
      </Row>
      <Field label="Tags"><TagInput value={form.tags} onChange={(tags) => set({ tags })} /></Field>
    </EditorShell>
  );
}
