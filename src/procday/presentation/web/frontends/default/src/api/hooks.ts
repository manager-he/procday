// Data hooks. Every change refreshes every query, because one change (e.g. completing a recurring task)
// can affect several views.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { useToast } from "../components/Toast";
import * as client from "./client";
import type { EventQuery, RecordQuery, ReminderQuery, TagKind, TaskQuery } from "./client";

export const useUser = () => useQuery({ queryKey: ["user"], queryFn: client.user.get, retry: false });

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

/** Run a change, refresh everything, and toast the outcome. Resolves to undefined when it failed. */
export function useMutate() {
  const queryClient = useQueryClient();
  const toast = useToast();
  return useCallback(
    async <T>(work: () => Promise<T>, done?: string): Promise<T | undefined> => {
      try {
        const result = await work();
        await queryClient.invalidateQueries();
        if (done) toast.success(done);
        return result;
      } catch (error) {
        toast.error(client.messageOf(error));
        return undefined;
      }
    },
    [queryClient, toast],
  );
}
