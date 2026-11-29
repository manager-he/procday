// Dates travel as local "YYYY-MM-DD" strings (which also sort correctly) and times as "HH:MM[:SS]".

const pad = (n: number) => String(n).padStart(2, "0");

export const toISO = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

export function parseISO(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

// The service's today, set by the app from GET /api/today before any page renders. "Today", "Tomorrow",
// default weeks and months are all measured from it, never from the browser's clock.
let serviceToday: string | undefined;

export function setToday(iso: string) {
  serviceToday = iso;
}

export function today(): string {
  if (serviceToday === undefined) throw new Error("today() called before the service's today was loaded");
  return serviceToday;
}

export function addDays(iso: string, days: number): string {
  const d = parseISO(iso);
  d.setDate(d.getDate() + days);
  return toISO(d);
}

/** Monday of the week containing `iso`. */
export function startOfWeek(iso: string): string {
  const d = parseISO(iso);
  return addDays(iso, -((d.getDay() + 6) % 7));
}

export const weekDays = (monday: string) => Array.from({ length: 7 }, (_, i) => addDays(monday, i));

export function monthRange(year: number, month: number): { start: string; end: string } {
  const last = new Date(year, month, 0).getDate();
  return { start: `${year}-${pad(month)}-01`, end: `${year}-${pad(month)}-${pad(last)}` };
}

export function shiftMonth(year: number, month: number, by: number): { year: number; month: number } {
  const d = new Date(year, month - 1 + by, 1);
  return { year: d.getFullYear(), month: d.getMonth() + 1 };
}

const fmt = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(undefined, options);
const shortDay = fmt({ weekday: "short", month: "short", day: "numeric" });
const longDay = fmt({ weekday: "long", month: "long", day: "numeric" });
const monthDay = fmt({ month: "short", day: "numeric" });
const monthYear = fmt({ month: "long", year: "numeric" });
const weekdayShort = fmt({ weekday: "short" });
const clock = fmt({ hour: "numeric", minute: "2-digit" });

/** "Today", "Tomorrow", "Yesterday", or "Thu, Nov 26". */
export function formatDay(iso: string): string {
  const now = today();
  if (iso === now) return "Today";
  if (iso === addDays(now, 1)) return "Tomorrow";
  if (iso === addDays(now, -1)) return "Yesterday";
  return shortDay.format(parseISO(iso));
}

/** formatDay for use mid-sentence: "today", "tomorrow", or "Thu, Nov 26". */
export function formatDayInline(iso: string): string {
  const label = formatDay(iso);
  return ["Today", "Tomorrow", "Yesterday"].includes(label) ? label.toLowerCase() : label;
}

export const formatLongDay = (iso: string) => longDay.format(parseISO(iso));
export const formatMonthDay = (iso: string) => monthDay.format(parseISO(iso));
export const formatMonth = (year: number, month: number) => monthYear.format(new Date(year, month - 1, 1));
export const formatWeekday = (iso: string) => weekdayShort.format(parseISO(iso));
export const dayOfMonth = (iso: string) => parseISO(iso).getDate();

export function formatWeek(monday: string): string {
  const sunday = addDays(monday, 6);
  return `${formatMonthDay(monday)} – ${formatMonthDay(sunday)}`;
}

/** "HH:MM:SS" → "9:30 AM" in the browser's locale. */
export function formatTime(time: string | null | undefined): string {
  if (!time) return "";
  const [h, m] = time.split(":").map(Number);
  return clock.format(new Date(2000, 0, 1, h, m));
}

/** "HH:MM:SS" → "HH:MM" for <input type="time">. */
export const inputTime = (time: string | null | undefined) => (time ? time.slice(0, 5) : "");

export function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 5) return "Good evening";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}
