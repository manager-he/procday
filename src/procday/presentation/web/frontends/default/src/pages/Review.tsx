import { ChevronLeft, ChevronRight, CircleCheck, CircleDashed } from "lucide-react";
import { useState } from "react";
import { useWeeklySummary } from "../api/hooks";
import { List, TaskRow } from "../components/items";
import { Button, EmptyState, IconButton, PageHeader, SectionTitle, Skeleton } from "../components/ui";
import { addDays, formatMonthDay, today } from "../lib/dates";

function Ring({ share }: { share: number }) {
  const r = 52;
  const circumference = 2 * Math.PI * r;
  return (
    <div className="relative size-36 shrink-0">
      <svg viewBox="0 0 120 120" className="size-full -rotate-90">
        <circle cx="60" cy="60" r={r} fill="none" strokeWidth="10" className="stroke-zinc-100 dark:stroke-zinc-800" />
        <circle
          cx="60" cy="60" r={r} fill="none" strokeWidth="10" strokeLinecap="round"
          className="stroke-indigo-500 transition-[stroke-dashoffset] duration-700"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - share)}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-semibold tracking-tight tabular-nums">{Math.round(share * 100)}%</span>
        <span className="text-xs text-zinc-500">done</span>
      </div>
    </div>
  );
}

export function ReviewPage() {
  const now = today();
  // Any day in the week picks it; the service decides where the week starts and ends.
  const [reference, setReference] = useState(now);
  const { data, isPending } = useWeeklySummary(reference);
  const thisWeek = data ? data.week_start <= now && now <= data.week_end : true;

  return (
    <>
      <PageHeader
        title="Weekly review"
        subtitle={data ? `${thisWeek ? "This week · " : ""}${formatMonthDay(data.week_start)} – ${formatMonthDay(data.week_end)}` : " "}
        actions={
          <div className="flex items-center">
            <IconButton icon={ChevronLeft} label="Previous week" onClick={() => setReference(addDays(reference, -7))} />
            <Button size="sm" variant="ghost" disabled={thisWeek} onClick={() => setReference(now)}>This week</Button>
            <IconButton icon={ChevronRight} label="Next week" onClick={() => setReference(addDays(reference, 7))} />
          </div>
        }
      />

      {isPending || !data ? (
        <div className="card"><Skeleton rows={4} /></div>
      ) : (
        <>
          <div className="card mb-8 flex flex-col items-center gap-8 p-6 sm:flex-row sm:p-8">
            <Ring share={data.completion_rate} />
            <div className="grid w-full flex-1 grid-cols-2 gap-4">
              <div className="rounded-2xl bg-indigo-50 p-5 dark:bg-indigo-500/10">
                <div className="text-3xl font-semibold tracking-tight text-indigo-700 tabular-nums dark:text-indigo-300">{data.completed_count}</div>
                <div className="mt-1 text-[13px] font-medium text-indigo-700/70 dark:text-indigo-300/70">Completed</div>
              </div>
              <div className="rounded-2xl bg-zinc-100 p-5 dark:bg-zinc-800/60">
                <div className="text-3xl font-semibold tracking-tight text-zinc-800 tabular-nums dark:text-zinc-200">{data.unfinished_count}</div>
                <div className="mt-1 text-[13px] font-medium text-zinc-500">Still open</div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
            <section>
              <SectionTitle count={data.completed_count}>Completed</SectionTitle>
              {data.completed_tasks.length ? (
                <List>{data.completed_tasks.map((t) => <TaskRow key={t.id} task={t} />)}</List>
              ) : (
                <div className="card"><EmptyState icon={CircleCheck} title="Nothing completed yet" /></div>
              )}
            </section>
            <section>
              <SectionTitle count={data.unfinished_count}>Still open</SectionTitle>
              {data.unfinished_tasks.length ? (
                <List>{data.unfinished_tasks.map((t) => <TaskRow key={t.id} task={t} />)}</List>
              ) : (
                <div className="card"><EmptyState icon={CircleDashed} title="Nothing left open" hint="A clean week." /></div>
              )}
            </section>
          </div>
        </>
      )}
    </>
  );
}
