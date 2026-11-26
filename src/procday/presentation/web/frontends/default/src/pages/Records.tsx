import { ChartColumn, ChevronLeft, ChevronRight, Hash, NotebookPen, Plus, Sigma } from "lucide-react";
import { useMemo, useState } from "react";
import type { RecordItem } from "../api/client";
import { useMonthlyOverview, useRecords } from "../api/hooks";
import { Button, EmptyState, IconButton, PageHeader, SectionTitle, Skeleton, StatCard, TagChip } from "../components/ui";
import { useEditor, useNewShortcut } from "../editors/EditorHost";
import { formatDay, formatMonth, monthRange, shiftMonth, today } from "../lib/dates";
import { formatValue, plural } from "../lib/format";

export function RecordsPage() {
  const now = today();
  const [month, setMonth] = useState(() => ({ year: Number(now.slice(0, 4)), month: Number(now.slice(5, 7)) }));
  const range = monthRange(month.year, month.month);
  const list = useRecords(range);
  const overview = useMonthlyOverview(month.year, month.month);
  const edit = useEditor();
  const inThisMonth = range.start <= now && now <= range.end;
  const newRecord = () => edit({ kind: "record", defaults: { record_date: inThisMonth ? now : range.start } });
  useNewShortcut(newRecord);

  const byDate = useMemo(() => {
    const groups = new Map<string, RecordItem[]>();
    for (const record of [...(list.data ?? [])].sort((a, b) => (b.record_date ?? "").localeCompare(a.record_date ?? ""))) {
      const key = record.record_date ?? "";
      groups.set(key, [...(groups.get(key) ?? []), record]);
    }
    return [...groups.entries()];
  }, [list.data]);

  const tagsByUnit = useMemo(() => {
    const units = new Map<string, { tag: string; total: number; count: number }[]>();
    for (const t of overview.data?.tag_totals ?? []) units.set(t.unit, [...(units.get(t.unit) ?? []), t]);
    return [...units.entries()].map(([unit, tags]) => [unit, tags.sort((a, b) => b.total - a.total)] as const);
  }, [overview.data]);

  const totals = Object.entries(overview.data?.totals_by_unit ?? {});

  return (
    <>
      <PageHeader
        title="Records"
        subtitle={formatMonth(month.year, month.month)}
        actions={
          <>
            <div className="flex items-center">
              <IconButton icon={ChevronLeft} label="Previous month" onClick={() => setMonth(shiftMonth(month.year, month.month, -1))} />
              <IconButton icon={ChevronRight} label="Next month" onClick={() => setMonth(shiftMonth(month.year, month.month, 1))} />
            </div>
            <Button variant="primary" icon={Plus} onClick={newRecord}>New record</Button>
          </>
        }
      />

      <div className="mb-8 grid grid-cols-2 gap-2 sm:gap-3 lg:grid-cols-3">
        <StatCard kind="record" icon={Hash} label="Records this month" value={overview.data?.record_count ?? "–"} />
        {totals.map(([unit, total]) => (
          <StatCard key={unit} kind="record" icon={Sigma} label={`Total ${unit}`} value={formatValue(total, unit)} />
        ))}
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section>
          <SectionTitle>Entries</SectionTitle>
          {list.isPending ? (
            <div className="card"><Skeleton rows={4} /></div>
          ) : byDate.length === 0 ? (
            <div className="card"><EmptyState icon={NotebookPen} title="No records this month" hint="Log time spent, money paid, or anything you measure." /></div>
          ) : (
            <div className="space-y-6">
              {byDate.map(([date, items]) => (
                <div key={date}>
                  <h3 className="mb-2 px-1 text-sm font-semibold text-zinc-800 dark:text-zinc-200">{date ? formatDay(date) : "No date"}</h3>
                  <div className="card divide-y divide-zinc-950/5 overflow-hidden dark:divide-white/5">
                    {items.map((record) => (
                      <button key={record.id} type="button" onClick={() => edit({ kind: "record", item: record })} className="flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-zinc-50 dark:hover:bg-white/[0.03]">
                        <span className="size-2 shrink-0 rounded-full bg-emerald-500" />
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-[15px] font-medium text-zinc-900 dark:text-zinc-100">{record.title}</div>
                          {record.tags.length > 0 && (
                            <div className="mt-1 flex flex-wrap gap-1.5">{record.tags.map((t) => <TagChip key={t} name={t} />)}</div>
                          )}
                        </div>
                        <span className="text-[15px] font-semibold text-zinc-900 tabular-nums dark:text-white">{formatValue(record.value, record.unit)}</span>
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <aside>
          <SectionTitle>By tag</SectionTitle>
          <div className="card p-5">
            {overview.isPending ? (
              <Skeleton rows={3} />
            ) : tagsByUnit.length === 0 ? (
              <EmptyState icon={ChartColumn} title="No tagged records" />
            ) : (
              <div className="space-y-6">
                {tagsByUnit.map(([unit, tags]) => {
                  const max = Math.max(...tags.map((t) => t.total), 1);
                  return (
                    <div key={unit}>
                      <div className="mb-3 text-xs font-semibold tracking-wide text-zinc-400 uppercase">{unit}</div>
                      <ul className="space-y-3">
                        {tags.map((t) => (
                          <li key={t.tag}>
                            <div className="mb-1 flex items-baseline justify-between gap-2 text-[13px]">
                              <span className="truncate font-medium text-zinc-700 dark:text-zinc-300">#{t.tag}</span>
                              <span className="shrink-0 text-zinc-500 tabular-nums">
                                {formatValue(t.total, unit)} <span className="text-zinc-400">· {plural(t.count, "entry", "entries")}</span>
                              </span>
                            </div>
                            <div className="h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                              <div className="h-full rounded-full bg-emerald-500 transition-[width] duration-500" style={{ width: `${(t.total / max) * 100}%` }} />
                            </div>
                          </li>
                        ))}
                      </ul>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </aside>
      </div>
    </>
  );
}
