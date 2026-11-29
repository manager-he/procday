// Data hooks. Every change refreshes every query, because one change (e.g. completing a recurring task)
// can affect several views.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { useConfirm } from "../components/Confirm";
import { useToast } from "../components/Toast";
import * as client from "./client";
import type { EventQuery, RecordQuery, ReminderQuery, TagKind, TaskQuery } from "./client";

export const useUser = () => useQuery({ queryKey: ["user"], queryFn: client.user.get, retry: false });

/** The service's today, checked every minute so the UI rolls over with the service's calendar. */
export const useToday = () =>
  useQuery({ queryKey: ["today"], queryFn: client.today.get, staleTime: 60_000, refetchInterval: 60_000 });

export const useAssistantAvailable = () =>
  useQuery({ queryKey: ["assistant"], queryFn: client.assistant.available, staleTime: Infinity });

export const useTasks = (query: TaskQuery) =>
  useQuery({ queryKey: ["tasks", query], queryFn: () => client.tasks.list(query) });

export const useEvents = (query: EventQuery) =>
  useQuery({ queryKey: ["events", query], queryFn: () => client.events.list(query) });

export const useReminders = (query: ReminderQuery) =>
  useQuery({ queryKey: ["reminders", query], queryFn: () => client.reminders.list(query) });

export const useRecords = (query: RecordQuery) =>
  useQuery({ queryKey: ["records", query], queryFn: () => client.records.list(query) });

export const useAgenda = (start: string, end: string) =>
  useQuery({ queryKey: ["agenda", start, end], queryFn: () => client.reports.agenda(start, end) });

export const useDailyAgenda = (start: string, end: string) =>
  useQuery({ queryKey: ["daily-agenda", start, end], queryFn: () => client.reports.dailyAgenda(start, end) });

/** The week containing `reference` (default: this week, by the service's calendar). */
export const useWeeklySummary = (reference?: string) =>
  useQuery({ queryKey: ["weekly", reference ?? "now"], queryFn: () => client.reports.weeklySummary(reference) });

export const useUnits = () => useQuery({ queryKey: ["units"], queryFn: client.units.list });

export const useMonthlyOverview = (year: number, month: number) =>
  useQuery({ queryKey: ["monthly", year, month], queryFn: () => client.reports.monthlyOverview(year, month) });

export const useTags = (kind?: TagKind) =>
  useQuery({ queryKey: ["tags", kind ?? "all"], queryFn: () => client.tags.list(kind) });

/** Run a change, refresh everything, and toast the outcome. When the server holds the change for the
 * user's yes (Confirm 01), its question is asked first. Resolves to undefined when it failed or the user
 * said no. */
export function useMutate() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const confirm = useConfirm();
  return useCallback(
    async <T>(work: () => Promise<T>, done?: string): Promise<T | undefined> => {
      try {
        const result = await confirmed(work, confirm);
        if (result === DECLINED) return undefined;
        await queryClient.invalidateQueries();
        if (done) toast.success(done);
        return result;
      } catch (error) {
        toast.error(client.messageOf(error));
        return undefined;
      }
    },
    [queryClient, toast, confirm],
  );
}

const DECLINED = Symbol("declined");

/** `work`'s result; on a 428, the held call's result after a yes, or DECLINED after a no. */
async function confirmed<T>(
  work: () => Promise<T>,
  confirm: (question: string) => Promise<boolean>,
): Promise<T | typeof DECLINED> {
  try {
    return await work();
  } catch (error) {
    const pending = error instanceof client.ApiError ? error.confirmation : undefined;
    if (!pending) throw error;
    if (!(await confirm(pending.question))) return DECLINED;
    // The server returns exactly what the held call would have returned.
    return (await client.confirmations.confirm(pending.token)) as T;
  }
}
