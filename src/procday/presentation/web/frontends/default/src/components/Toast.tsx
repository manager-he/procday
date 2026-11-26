import { CircleAlert, CircleCheck } from "lucide-react";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { cx } from "./ui";

type Toast = { id: number; kind: "success" | "error"; text: string };
type ToastApi = { success: (text: string) => void; error: (text: string) => void };

const ToastContext = createContext<ToastApi>({ success: () => {}, error: () => {} });
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);

  const push = useCallback((kind: Toast["kind"], text: string) => {
    const id = next.current++;
    setToasts((current) => [...current.slice(-2), { id, kind, text }]);
    window.setTimeout(() => setToasts((current) => current.filter((toast) => toast.id !== id)), kind === "error" ? 6000 : 3200);
  }, []);

  const api = useMemo(() => ({ success: (text: string) => push("success", text), error: (text: string) => push("error", text) }), [push]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex flex-col items-center gap-2 px-4 md:bottom-6">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={cx(
              "pointer-events-auto flex max-w-md animate-toast-in items-start gap-2.5 rounded-2xl px-4 py-3 text-sm font-medium shadow-lg ring-1",
              "bg-zinc-900 text-white ring-white/10 dark:bg-zinc-100 dark:text-zinc-900 dark:ring-zinc-950/10",
            )}
          >
            {toast.kind === "error" ? (
              <CircleAlert className="mt-px size-4 shrink-0 text-rose-400 dark:text-rose-600" />
            ) : (
              <CircleCheck className="mt-px size-4 shrink-0 text-emerald-400 dark:text-emerald-600" />
            )}
            {toast.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
