import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { IconButton } from "./ui";

// Open modals, oldest first: Escape closes only the top one (a confirmation above an editor).
const stack: object[] = [];

/** A centred dialog on desktop, a bottom sheet on phones. Escape or a click outside closes it. */
export function Modal({ title, onClose, children, footer }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode }) {
  const close = useRef(onClose);
  close.current = onClose;

  useEffect(() => {
    const me = {};
    stack.push(me);
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && stack.at(-1) === me && close.current();
    window.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      stack.splice(stack.indexOf(me), 1);
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
    };
  }, []);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-6" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 animate-fade-in bg-zinc-950/30 backdrop-blur-[2px] dark:bg-black/60" onClick={onClose} />
      <div className="relative flex max-h-[92dvh] w-full animate-rise-in flex-col rounded-t-3xl bg-white shadow-2xl ring-1 ring-zinc-950/5 sm:max-w-lg sm:rounded-2xl dark:bg-zinc-900 dark:ring-white/10">
        <div className="flex items-center justify-between px-6 pt-5 pb-2">
          <h2 className="text-lg font-semibold tracking-tight text-zinc-900 dark:text-white">{title}</h2>
          <IconButton icon={X} label="Close" onClick={onClose} className="-mr-2" />
        </div>
        <div className="overflow-y-auto px-6 pt-2 pb-6">{children}</div>
        {footer && (
          <div className="flex items-center gap-2 border-t border-zinc-950/5 px-6 py-4 pb-[max(1rem,env(safe-area-inset-bottom))] dark:border-white/10">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
