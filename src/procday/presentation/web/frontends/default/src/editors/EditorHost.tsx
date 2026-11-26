import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { CalendarEvent, EventCreate, RecordCreate, RecordItem, Reminder, ReminderCreate, Task, TaskCreate } from "../api/client";
import { EventEditor } from "./EventEditor";
import { RecordEditor } from "./RecordEditor";
import { ReminderEditor } from "./ReminderEditor";
import { TaskEditor } from "./TaskEditor";

export type EditorRequest =
  | { kind: "task"; item?: Task; defaults?: Partial<TaskCreate> }
  | { kind: "event"; item?: CalendarEvent; defaults?: Partial<EventCreate> }
  | { kind: "reminder"; item?: Reminder; defaults?: Partial<ReminderCreate> }
  | { kind: "record"; item?: RecordItem; defaults?: Partial<RecordCreate> };

const EditorContext = createContext<(request: EditorRequest) => void>(() => {});

/** Open the editor for a new or existing item from anywhere. */
export const useEditor = () => useContext(EditorContext);

export function EditorHost({ children }: { children: ReactNode }) {
  const [request, setRequest] = useState<EditorRequest | null>(null);
  const close = () => setRequest(null);
  return (
    <EditorContext.Provider value={setRequest}>
      {children}
      {request?.kind === "task" && <TaskEditor item={request.item} defaults={request.defaults} onClose={close} />}
      {request?.kind === "event" && <EventEditor item={request.item} defaults={request.defaults} onClose={close} />}
      {request?.kind === "reminder" && <ReminderEditor item={request.item} defaults={request.defaults} onClose={close} />}
      {request?.kind === "record" && <RecordEditor item={request.item} defaults={request.defaults} onClose={close} />}
    </EditorContext.Provider>
  );
}

const typing = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));

/** `n` runs the page's "New …" action when nothing is being typed and no dialog is open. */
export function useNewShortcut(action: () => void) {
  const latest = useRef(action);
  latest.current = action;
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "n" || event.metaKey || event.ctrlKey || event.altKey || typing(event.target)) return;
      if (document.querySelector('[role="dialog"]')) return;
      event.preventDefault();
      latest.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}
