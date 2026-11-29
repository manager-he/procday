import { Bell, CalendarDays, ChartColumn, CircleCheck, Sun, Tag, TrendingUp, type LucideIcon } from "lucide-react";
import { useEffect, type ComponentType } from "react";
import { useToday, useUser } from "./api/hooks";
import { AssistantButton } from "./components/Assistant";
import { Logo } from "./components/Logo";
import { cx, EmptyState } from "./components/ui";
import { CalendarPage } from "./pages/Calendar";
import { RecordsPage } from "./pages/Records";
import { RemindersPage } from "./pages/Reminders";
import { ReviewPage } from "./pages/Review";
import { SetupPage } from "./pages/Setup";
import { TagsPage } from "./pages/Tags";
import { TasksPage } from "./pages/Tasks";
import { TodayPage } from "./pages/Today";
import { setToday } from "./lib/dates";
import { Link, usePath } from "./lib/router";

type Page = { path: string; label: string; icon: LucideIcon; component: ComponentType };

const PAGES: Page[] = [
  { path: "/", label: "Today", icon: Sun, component: TodayPage },
  { path: "/tasks", label: "Tasks", icon: CircleCheck, component: TasksPage },
  { path: "/calendar", label: "Calendar", icon: CalendarDays, component: CalendarPage },
  { path: "/reminders", label: "Reminders", icon: Bell, component: RemindersPage },
  { path: "/records", label: "Records", icon: ChartColumn, component: RecordsPage },
  { path: "/review", label: "Review", icon: TrendingUp, component: ReviewPage },
  { path: "/tags", label: "Tags", icon: Tag, component: TagsPage },
];

function NotFound() {
  return <EmptyState icon={Sun} title="Page not found" hint="Pick a section from the menu." />;
}

function Sidebar({ path, userName }: { path: string; userName: string }) {
  return (
    <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col border-r border-zinc-950/5 bg-white/60 px-3 py-5 backdrop-blur md:flex dark:border-white/5 dark:bg-zinc-900/40">
      <Link to="/" className="mb-7 flex items-center gap-2.5 px-3">
        <Logo className="size-7" />
        <span className="text-[17px] font-semibold tracking-tight">ProcDay</span>
      </Link>
      <nav className="flex flex-1 flex-col gap-0.5">
        {PAGES.map(({ path: to, label, icon: Icon }) => {
          const active = to === path;
          return (
            <Link
              key={to}
              to={to}
              aria-current={active ? "page" : undefined}
              className={cx(
                "flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition",
                active ? "bg-zinc-950/[0.05] text-zinc-900 dark:bg-white/[0.07] dark:text-white" : "text-zinc-500 hover:bg-zinc-950/[0.03] hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-white/[0.04] dark:hover:text-zinc-100",
              )}
            >
              <Icon className={cx("size-[18px]", active && "text-indigo-600 dark:text-indigo-400")} strokeWidth={2} />
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="flex items-center gap-3 rounded-xl px-3 py-2">
        <span className="flex size-8 items-center justify-center rounded-full bg-zinc-200 text-[13px] font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
          {userName.slice(0, 1).toUpperCase()}
        </span>
        <span className="truncate text-sm font-medium text-zinc-700 dark:text-zinc-300">{userName}</span>
      </div>
    </aside>
  );
}

function MobileBars({ path }: { path: string }) {
  return (
    <>
      <header className="sticky top-0 z-30 flex items-center gap-2.5 border-b border-zinc-950/5 bg-zinc-50/80 px-5 pt-[max(0.75rem,env(safe-area-inset-top))] pb-3 backdrop-blur-lg md:hidden dark:border-white/5 dark:bg-zinc-950/80">
        <Logo className="size-7" />
        <span className="text-[17px] font-semibold tracking-tight">ProcDay</span>
      </header>
      <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-7 border-t border-zinc-950/5 bg-white/85 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg md:hidden dark:border-white/5 dark:bg-zinc-900/85">
        {PAGES.map(({ path: to, label, icon: Icon }) => (
          <Link key={to} to={to} className={cx("flex min-w-0 flex-col items-center gap-0.5 py-2 text-[10px] font-medium", to === path ? "text-indigo-600 dark:text-indigo-400" : "text-zinc-500")}>
            <Icon className="size-5" strokeWidth={2} />
            {label}
          </Link>
        ))}
      </nav>
    </>
  );
}

export function App() {
  const path = usePath();
  const userQuery = useUser();
  const todayQuery = useToday();
  const page = PAGES.find((p) => p.path === path);

  useEffect(() => {
    document.title = page && page.path !== "/" ? `${page.label} · ProcDay` : "ProcDay";
  }, [page]);

  if (userQuery.isPending || todayQuery.isPending) return <div className="min-h-dvh" />;
  if (userQuery.error || todayQuery.error) {
    return (
      <div className="flex min-h-dvh items-center justify-center p-6">
        <EmptyState icon={Sun} title="Cannot reach ProcDay" hint="Start the server with `uv run procday-web`, then reload this page." />
      </div>
    );
  }
  const user = userQuery.data;
  if (!user) return <SetupPage />;

  // Pages read today() while rendering; keying on it re-renders them when the service's day changes.
  const now = todayQuery.data;
  setToday(now);
  const Current = page?.component ?? NotFound;
  return (
    <div className="min-h-dvh">
      <Sidebar path={path} userName={user.name} />
      <MobileBars path={path} />
      <main className="min-w-0 px-4 pt-6 pb-28 sm:px-8 md:ml-60 md:pt-10 md:pb-16">
        <div key={`${path} ${now}`} className="mx-auto max-w-5xl animate-fade-in">
          <Current />
        </div>
      </main>
      <AssistantButton />
    </div>
  );
}
