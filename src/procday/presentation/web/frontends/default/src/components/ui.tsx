import { Check, Flag, type LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";

export const cx = (...classes: (string | false | null | undefined)[]) => classes.filter(Boolean).join(" ");

// Item kinds: one colour each, used for small accents only.
export const tone = {
  task: { text: "text-indigo-600 dark:text-indigo-400", bg: "bg-indigo-500", soft: "bg-indigo-50 dark:bg-indigo-500/10", ring: "hover:border-indigo-500" },
  event: { text: "text-sky-600 dark:text-sky-400", bg: "bg-sky-500", soft: "bg-sky-50 dark:bg-sky-500/10", ring: "hover:border-sky-500" },
  reminder: { text: "text-amber-600 dark:text-amber-400", bg: "bg-amber-500", soft: "bg-amber-50 dark:bg-amber-500/10", ring: "hover:border-amber-500" },
  record: { text: "text-emerald-600 dark:text-emerald-400", bg: "bg-emerald-500", soft: "bg-emerald-50 dark:bg-emerald-500/10", ring: "hover:border-emerald-500" },
} as const;
export type Tone = keyof typeof tone;

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md";
  icon?: LucideIcon;
};

export function Button({ variant = "secondary", size = "md", icon: Icon, className, children, ...props }: ButtonProps) {
  return (
    <button
      type="button"
      className={cx(
        "inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl font-medium whitespace-nowrap transition select-none",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-500 disabled:pointer-events-none disabled:opacity-50",
        size === "sm" ? "h-8 px-2.5 text-[13px]" : "h-10 px-4 text-sm",
        variant === "primary" && "bg-indigo-600 text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 active:bg-indigo-700",
        variant === "secondary" &&
          "bg-white text-zinc-700 shadow-[0_1px_2px_rgb(0_0_0/0.04)] ring-1 ring-zinc-950/10 hover:bg-zinc-50 dark:bg-zinc-900 dark:text-zinc-200 dark:ring-white/10 dark:hover:bg-zinc-800",
        variant === "ghost" && "text-zinc-600 hover:bg-zinc-950/5 dark:text-zinc-400 dark:hover:bg-white/5",
        variant === "danger" && "text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-500/10",
        className,
      )}
      {...props}
    >
      {Icon && <Icon className={size === "sm" ? "size-3.5" : "size-4"} strokeWidth={2.2} />}
      {children}
    </button>
  );
}

export function IconButton({ icon: Icon, label, className, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { icon: LucideIcon; label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cx(
        "inline-flex size-9 items-center justify-center rounded-xl text-zinc-500 transition hover:bg-zinc-950/5 hover:text-zinc-800 dark:text-zinc-400 dark:hover:bg-white/5 dark:hover:text-zinc-100",
        "focus-visible:outline-2 focus-visible:outline-indigo-500",
        className,
      )}
      {...props}
    >
      <Icon className="size-[18px]" strokeWidth={2} />
    </button>
  );
}

export function Field({ label, hint, children, className }: { label: string; hint?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <label className={cx("block", className)}>
      <span className="mb-1.5 block text-[13px] font-medium text-zinc-600 dark:text-zinc-400">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-xs text-zinc-500">{hint}</span>}
    </label>
  );
}

export const Input = ({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) => (
  <input className={cx("field", className)} {...props} />
);

export const Textarea = ({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) => (
  <textarea rows={3} className={cx("field resize-none", className)} {...props} />
);

export const Select = ({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) => (
  <select className={cx("field appearance-none bg-[length:16px] bg-[right_12px_center] bg-no-repeat pr-9", className)} style={{ backgroundImage: CHEVRON }} {...props} />
);
const CHEVRON = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2371717a' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E")`;

export function Segmented<T extends string | number>({ value, options, onChange }: {
  value: T | null;
  options: { value: T; label: ReactNode }[];
  onChange: (value: T) => void;
}) {
  return (
    <div className="inline-flex w-full rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800/70">
      {options.map((option) => (
        <button
          key={String(option.value)}
          type="button"
          onClick={() => onChange(option.value)}
          className={cx(
            "flex flex-1 items-center justify-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[13px] font-medium whitespace-nowrap transition",
            option.value === value
              ? "bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white"
              : "text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200",
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (checked: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className="inline-flex items-center gap-2.5 text-[13px] font-medium text-zinc-600 dark:text-zinc-400">
      <span className={cx("relative h-5 w-9 rounded-full transition", checked ? "bg-indigo-600" : "bg-zinc-300 dark:bg-zinc-700")}>
        <span className={cx("absolute top-0.5 left-0.5 size-4 rounded-full bg-white shadow transition", checked && "translate-x-4")} />
      </span>
      {label}
    </button>
  );
}

/** A round completion checkbox in the item kind's colour. */
export function CheckCircle({ checked, onChange, kind = "task", label }: { checked: boolean; onChange: () => void; kind?: Tone; label: string }) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={checked}
      aria-label={label}
      onClick={(event) => {
        event.stopPropagation();
        onChange();
      }}
      className={cx(
        "group/check mt-px flex size-[22px] shrink-0 items-center justify-center rounded-full border-[1.5px] transition",
        checked ? cx(tone[kind].bg, "border-transparent text-white") : cx("border-zinc-300 dark:border-zinc-600", tone[kind].ring),
      )}
    >
      <Check className={cx("size-3.5 transition", checked ? "opacity-100" : "opacity-0 group-hover/check:opacity-40")} strokeWidth={3} />
    </button>
  );
}

export function TagChip({ name, className }: { name: string; className?: string }) {
  return (
    <span className={cx("inline-flex items-center rounded-md bg-zinc-100 px-1.5 py-0.5 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400", className)}>
      <span className="mr-px text-zinc-400 dark:text-zinc-500">#</span>
      {name}
    </span>
  );
}

const PRIORITY = {
  1: "text-rose-500",
  2: "text-amber-500",
  3: "text-sky-500",
} as Record<number, string>;

export function PriorityFlag({ priority, always = false }: { priority: number; always?: boolean }) {
  if (!PRIORITY[priority] && !always) return null;
  return (
    <span title={`Priority ${priority}`} className={cx("inline-flex items-center gap-0.5 text-xs font-semibold", PRIORITY[priority] ?? "text-zinc-400")}>
      <Flag className="size-3.5" strokeWidth={2.4} fill="currentColor" fillOpacity={0.15} />P{priority}
    </span>
  );
}

export function Meta({ icon: Icon, children, className }: { icon?: LucideIcon; children: ReactNode; className?: string }) {
  return (
    <span className={cx("inline-flex items-center gap-1 text-xs text-zinc-500 tabular-nums dark:text-zinc-400", className)}>
      {Icon && <Icon className="size-3.5" strokeWidth={2} />}
      {children}
    </span>
  );
}

export function EmptyState({ icon: Icon, title, hint }: { icon: LucideIcon; title: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-3 flex size-11 items-center justify-center rounded-2xl bg-zinc-100 text-zinc-400 dark:bg-zinc-800 dark:text-zinc-500">
        <Icon className="size-5" strokeWidth={1.8} />
      </div>
      <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">{title}</p>
      {hint && <p className="mt-1 max-w-xs text-[13px] text-zinc-500">{hint}</p>}
    </div>
  );
}

export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3 p-4" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex animate-pulse items-start gap-3">
          <div className="size-5 rounded-full bg-zinc-200/80 dark:bg-zinc-800" />
          <div className="flex-1 space-y-2">
            <div className="h-3.5 rounded bg-zinc-200/80 dark:bg-zinc-800" style={{ width: `${70 - i * 12}%` }} />
            <div className="h-2.5 w-1/4 rounded bg-zinc-100 dark:bg-zinc-800/60" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[26px] font-semibold tracking-tight text-zinc-900 dark:text-white">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function SectionTitle({ children, count, tone: color, action }: { children: ReactNode; count?: number; tone?: string; action?: ReactNode }) {
  return (
    <div className="mb-2 flex items-center justify-between px-1">
      <h2 className={cx("flex items-center gap-2 text-[13px] font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400", color)}>
        {children}
        {count !== undefined && <span className="rounded-full bg-zinc-200/70 px-1.5 text-[11px] font-semibold text-zinc-600 tabular-nums dark:bg-zinc-800 dark:text-zinc-400">{count}</span>}
      </h2>
      {action}
    </div>
  );
}

export function StatCard({ label, value, icon: Icon, kind }: { label: string; value: ReactNode; icon: LucideIcon; kind: Tone }) {
  return (
    <div className="card flex min-w-0 items-center gap-4 p-3.5 sm:p-4">
      <div className={cx("hidden size-10 shrink-0 items-center justify-center rounded-xl sm:flex", tone[kind].soft, tone[kind].text)}>
        <Icon className="size-5" strokeWidth={2} />
      </div>
      <div className="min-w-0">
        <div className="truncate text-xl font-semibold tracking-tight text-zinc-900 tabular-nums dark:text-white">{value}</div>
        <div className="truncate text-xs text-zinc-500 sm:text-[13px] dark:text-zinc-400">{label}</div>
      </div>
    </div>
  );
}
