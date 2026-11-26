import { useState } from "react";
import { tasks, type Task, type TaskCreate } from "../api/client";
import { useMutate } from "../api/hooks";
import { TagInput } from "../components/TagInput";
import { Field, Input, PriorityFlag, Segmented, Textarea } from "../components/ui";
import { inputTime } from "../lib/dates";
import { compact, orNull } from "../lib/format";
import { EditorShell, FormError, noRecurrence, RecurrenceField, Row, SeriesNote, TitleInput, toRecurrence } from "./shared";

export function TaskEditor({ item, defaults, onClose }: { item?: Task; defaults?: Partial<TaskCreate>; onClose: () => void }) {
  const mutate = useMutate();
  const [form, setForm] = useState({
    title: item?.title ?? defaults?.title ?? "",
    description: item?.description ?? "",
    target_date: item?.target_date ?? defaults?.target_date ?? "",
    target_time: inputTime(item?.target_time),
    ddl_date: item?.ddl_date ?? defaults?.ddl_date ?? "",
    ddl_time: inputTime(item?.ddl_time),
    // null: not chosen, so the service applies its default priority.
    priority: (item?.priority ?? defaults?.priority ?? null) as number | null,
    tags: item?.tags ?? defaults?.tags ?? [],
  });
  const [recurrence, setRecurrence] = useState(noRecurrence);
  const [error, setError] = useState("");
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));

  const save = async () => {
    const fields = {
      title: form.title.trim(),
      description: orNull(form.description),
      target_date: form.target_date || null,
      target_time: form.target_time || null,
      ddl_date: form.ddl_date || null,
      ddl_time: form.ddl_time || null,
      priority: form.priority ?? undefined,
      tags: form.tags,
    };
    if (!item) {
      const repeat = toRecurrence(recurrence);
      if (repeat && !fields.target_date) return setError("Pick a date for the task to repeat from.");
      const done = await mutate(() => tasks.create(compact({ ...fields, recurrence: repeat })), "Task added");
      if (done) onClose();
    } else if (await mutate(() => tasks.update(item.id, fields), "Task saved")) {
      onClose();
    }
  };

  const remove = item ? async () => void ((await mutate(() => tasks.remove(item.id), "Task deleted")) && onClose()) : undefined;

  return (
    <EditorShell title={item ? "Edit task" : "New task"} onClose={onClose} onSave={save} onDelete={remove} saveLabel={item ? "Save" : "Add task"}>
      <TitleInput value={form.title} onChange={(title) => set({ title })} placeholder="What needs doing?" />
      <Textarea value={form.description} onChange={(event) => set({ description: event.target.value })} placeholder="Notes" rows={2} />
      <Row>
        <Field label="Date"><Input type="date" value={form.target_date} onChange={(event) => set({ target_date: event.target.value })} /></Field>
        <Field label="Time"><Input type="time" value={form.target_time} onChange={(event) => set({ target_time: event.target.value })} /></Field>
      </Row>
      <Row>
        <Field label="Deadline"><Input type="date" value={form.ddl_date} onChange={(event) => set({ ddl_date: event.target.value })} /></Field>
        <Field label="Deadline time"><Input type="time" value={form.ddl_time} onChange={(event) => set({ ddl_time: event.target.value })} /></Field>
      </Row>
      <Field label="Priority" hint={form.priority === null ? "Not set: the default priority is used." : undefined}>
        <Segmented
          value={form.priority}
          onChange={(priority) => set({ priority })}
          options={[1, 2, 3, 4].map((p) => ({ value: p, label: <PriorityFlag priority={p} always /> }))}
        />
      </Field>
      <Field label="Tags"><TagInput value={form.tags} onChange={(tags) => set({ tags })} /></Field>
      {!item && <RecurrenceField value={recurrence} onChange={setRecurrence} />}
      {item?.recurrence_id != null && <SeriesNote>Title, notes, tags, and priority apply to every task in this series.</SeriesNote>}
      <FormError>{error}</FormError>
    </EditorShell>
  );
}
