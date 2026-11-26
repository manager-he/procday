import { useState } from "react";
import { events, type CalendarEvent, type EventCreate, type EventStatus } from "../api/client";
import { useMutate } from "../api/hooks";
import { TagInput } from "../components/TagInput";
import { Field, Input, Segmented, Textarea } from "../components/ui";
import { inputTime } from "../lib/dates";
import { compact, orNull } from "../lib/format";
import { EditorShell, FormError, noRecurrence, RecurrenceField, Row, SeriesNote, TitleInput, toRecurrence } from "./shared";

export const EVENT_STATUSES: { value: EventStatus; label: string }[] = [
  { value: "todo", label: "To do" },
  { value: "in progress", label: "In progress" },
  { value: "completed", label: "Done" },
  { value: "missed", label: "Missed" },
];

export function EventEditor({ item, defaults, onClose }: { item?: CalendarEvent; defaults?: Partial<EventCreate>; onClose: () => void }) {
  const mutate = useMutate();
  const [form, setForm] = useState({
    title: item?.title ?? defaults?.title ?? "",
    description: item?.description ?? "",
    begin_date: item?.begin_date ?? defaults?.begin_date ?? "",
    begin_time: inputTime(item?.begin_time),
    end_date: item?.end_date ?? "",
    end_time: inputTime(item?.end_time),
    location: item?.location ?? "",
    link: item?.link ?? "",
    tags: item?.tags ?? defaults?.tags ?? [],
    status: (item?.status ?? "todo") as EventStatus,
  });
  const [recurrence, setRecurrence] = useState(noRecurrence);
  const [error, setError] = useState("");
  const set = (patch: Partial<typeof form>) => setForm((current) => ({ ...current, ...patch }));

  const save = async () => {
    const fields = {
      title: form.title.trim(),
      description: orNull(form.description),
      begin_date: form.begin_date || null,
      begin_time: form.begin_time || null,
      end_date: form.end_date || null,
      end_time: form.end_time || null,
      location: orNull(form.location),
      link: orNull(form.link),
      tags: form.tags,
    };
    if (!item) {
      const repeat = toRecurrence(recurrence);
      if (repeat && !fields.begin_date) return setError("Pick a start date for the event to repeat from.");
      const done = await mutate(() => events.create(compact({ ...fields, recurrence: repeat })), "Event added");
      if (done) onClose();
    } else if (await mutate(() => events.update(item.id, { ...fields, status: form.status }), "Event saved")) {
      onClose();
    }
  };

  const remove = item ? async () => void ((await mutate(() => events.remove(item.id), "Event deleted")) && onClose()) : undefined;

  return (
    <EditorShell title={item ? "Edit event" : "New event"} onClose={onClose} onSave={save} onDelete={remove} saveLabel={item ? "Save" : "Add event"}>
      <TitleInput value={form.title} onChange={(title) => set({ title })} placeholder="Event name" />
      <Textarea value={form.description} onChange={(event) => set({ description: event.target.value })} placeholder="Notes" rows={2} />
      <Row>
        <Field label="Starts"><Input type="date" value={form.begin_date} onChange={(event) => set({ begin_date: event.target.value })} /></Field>
        <Field label="Start time"><Input type="time" value={form.begin_time} onChange={(event) => set({ begin_time: event.target.value })} /></Field>
      </Row>
      <Row>
        <Field label="Ends"><Input type="date" value={form.end_date} onChange={(event) => set({ end_date: event.target.value })} /></Field>
        <Field label="End time"><Input type="time" value={form.end_time} onChange={(event) => set({ end_time: event.target.value })} /></Field>
      </Row>
      <Row>
        <Field label="Location"><Input value={form.location} onChange={(event) => set({ location: event.target.value })} placeholder="Where" /></Field>
        <Field label="Link"><Input type="url" value={form.link} onChange={(event) => set({ link: event.target.value })} placeholder="https://" /></Field>
      </Row>
      <Field label="Tags"><TagInput value={form.tags} onChange={(tags) => set({ tags })} /></Field>
      {item && (
        <Field label="Status">
          <Segmented value={form.status} onChange={(status) => set({ status })} options={EVENT_STATUSES} />
        </Field>
      )}
      {!item && <RecurrenceField value={recurrence} onChange={setRecurrence} />}
      {item?.recurrence_id != null && <SeriesNote>Title, notes, tags, location, and link apply to every event in this series.</SeriesNote>}
      <FormError>{error}</FormError>
    </EditorShell>
  );
}
