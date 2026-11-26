import { cx } from "./ui";

export function Logo({ className }: { className?: string }) {
  return (
    <span className={cx("flex items-center justify-center rounded-[30%] bg-gradient-to-br from-indigo-400 to-indigo-600 text-white shadow-sm shadow-indigo-600/30", className)}>
      <svg viewBox="0 0 32 32" className="size-[62%]" aria-hidden>
        <path d="M9 16.5l4.5 4.5L23 11.5" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  );
}
