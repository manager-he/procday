import { useQueryClient } from "@tanstack/react-query";
import { MessageCircle, RotateCcw, SendHorizontal } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, assistant, messageOf, type AgentReply, type PendingConfirmation } from "../api/client";
import { useAssistantAvailable } from "../api/hooks";
import { Modal } from "./Modal";
import { Button, cx, IconButton } from "./ui";

type Line = { from: "you" | "assistant" | "error"; text: string };

/** A floating button that opens the plain-English assistant; shown only when the server has a model. */
export function AssistantButton() {
  const { data: available } = useAssistantAvailable();
  const [open, setOpen] = useState(false);
  if (!available) return null;
  return (
    <>
      <button
        type="button"
        aria-label="Ask the assistant"
        onClick={() => setOpen(true)}
        className="fixed right-4 bottom-20 z-40 flex size-12 items-center justify-center rounded-full bg-indigo-600 text-white shadow-lg shadow-indigo-600/30 transition hover:bg-indigo-500 md:right-8 md:bottom-8"
      >
        <MessageCircle className="size-5" />
      </button>
      {open && <AssistantDialog onClose={() => setOpen(false)} />}
    </>
  );
}

function AssistantDialog({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [lines, setLines] = useState<Line[]>([]);
  const [conversation, setConversation] = useState<string>();
  const [pending, setPending] = useState<PendingConfirmation | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  // A block body: React would treat a returned value (scrollIntoView returns a Promise in newer
  // browsers) as this effect's cleanup and crash calling it.
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [lines, pending]);

  const add = (line: Line) => setLines((current) => [...current, line]);

  /** Run one assistant call and show its reply; any reply may have changed data, so refresh everything. */
  const run = async (call: () => Promise<AgentReply>) => {
    setBusy(true);
    try {
      const reply = await call();
      setConversation(reply.conversation_id);
      setPending(reply.pending);
      if (reply.text) add({ from: "assistant", text: reply.text });
      if (reply.actions.length) await queryClient.invalidateQueries();
    } catch (error) {
      add({ from: "error", text: messageOf(error) });
    } finally {
      setBusy(false);
    }
  };

  const send = async (event: FormEvent) => {
    event.preventDefault();
    const message = draft.trim();
    if (!message || busy) return;
    setDraft("");
    add({ from: "you", text: message });
    await run(async () => {
      try {
        return await assistant.ask(message, conversation);
      } catch (error) {
        // The conversation expired on the server: carry on in a new one.
        if (error instanceof ApiError && error.status === 404 && conversation) return assistant.ask(message);
        throw error;
      }
    });
  };

  const answer = (approve: boolean) => {
    if (!pending || !conversation) return;
    add({ from: "you", text: approve ? "Yes" : "No" });
    void run(() => assistant.answer(conversation, pending.token, approve));
  };

  const restart = () => {
    if (conversation) void assistant.end(conversation).catch(() => {});
    setConversation(undefined);
    setPending(null);
    setLines([]);
  };

  return (
    <Modal title="Assistant" onClose={onClose}>
      <div className="flex min-h-[40dvh] flex-col gap-3">
        {lines.length === 0 && (
          <p className="text-sm text-zinc-500">Ask in plain English, e.g. “add a task to call mom tomorrow”.</p>
        )}
        {lines.map((line, index) => (
          <p
            key={index}
            className={cx(
              "max-w-[85%] rounded-2xl px-3.5 py-2 text-sm whitespace-pre-wrap",
              line.from === "you" && "self-end bg-indigo-600 text-white",
              line.from === "assistant" && "self-start bg-zinc-100 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-100",
              line.from === "error" && "self-start text-rose-600 dark:text-rose-400",
            )}
          >
            {line.text}
          </p>
        ))}
        {pending && (
          <div className="self-start rounded-2xl bg-amber-50 px-3.5 py-3 text-sm dark:bg-amber-500/10">
            <p className="mb-2 text-zinc-800 dark:text-zinc-100">{pending.question}</p>
            <div className="flex gap-2">
              <Button size="sm" variant="primary" disabled={busy} onClick={() => answer(true)}>Yes</Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => answer(false)}>No</Button>
            </div>
          </div>
        )}
        {busy && <p className="self-start text-sm text-zinc-400">Thinking…</p>}
        <div ref={bottom} />
      </div>
      <form onSubmit={send} className="sticky bottom-0 mt-4 flex items-center gap-2 bg-white pt-2 dark:bg-zinc-900">
        <IconButton icon={RotateCcw} label="New conversation" onClick={restart} />
        <input
          autoFocus
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Message"
          aria-label="Message"
          className="field flex-1"
        />
        <Button type="submit" variant="primary" icon={SendHorizontal} disabled={busy || !draft.trim()}>Send</Button>
      </form>
    </Modal>
  );
}
