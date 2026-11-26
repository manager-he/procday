import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { messageOf, user } from "../api/client";
import { Logo } from "../components/Logo";
import { Button, Field, Input } from "../components/ui";

/** First launch: create the one user. */
export function SetupPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    try {
      await user.setUp({ name: name.trim(), email: email.trim() || null });
      await queryClient.invalidateQueries();
    } catch (e) {
      setError(messageOf(e));
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-dvh items-center justify-center bg-[radial-gradient(60rem_30rem_at_50%_-10%,rgb(99_102_241/0.12),transparent)] p-6">
      <form onSubmit={submit} className="card w-full max-w-sm animate-rise-in p-8">
        <Logo className="mb-6 size-11" />
        <h1 className="text-2xl font-semibold tracking-tight">Welcome to ProcDay</h1>
        <p className="mt-1.5 mb-7 text-sm text-zinc-500 dark:text-zinc-400">Plan your day, keep track of what matters, and look back on your week.</p>
        <div className="space-y-4">
          <Field label="Your name">
            <Input autoFocus required value={name} onChange={(e) => setName(e.target.value)} placeholder="Ada Lovelace" />
          </Field>
          <Field label="Email" hint="Optional">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          </Field>
          {error && <p className="text-[13px] font-medium text-rose-600">{error}</p>}
          <Button variant="primary" type="submit" disabled={busy || !name.trim()} className="w-full">Get started</Button>
        </div>
      </form>
    </div>
  );
}
