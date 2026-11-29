// The only module that talks to the backend. Types come from schema.ts, generated from ../../openapi.json.
import createClient from "openapi-fetch";
import type { components, operations } from "./schema";

const api = createClient<import("./schema").paths>({ baseUrl: "" });

type S = components["schemas"];
export type User = S["UserOut"];
export type Task = S["TaskOut"];
export type TaskCreate = S["TaskCreate"];
export type TaskUpdate = S["TaskUpdate"];
export type CalendarEvent = S["EventOut"];
export type EventCreate = S["EventCreate"];
export type EventUpdate = S["EventUpdate"];
export type Reminder = S["ReminderOut"];
export type ReminderCreate = S["ReminderCreate"];
export type ReminderUpdate = S["ReminderUpdate"];
export type RecordItem = S["RecordOut"];
export type RecordCreate = S["RecordCreate"];
export type RecordUpdate = S["RecordUpdate"];
export type Recurrence = S["Recurrence"];
export type WeeklySummary = S["WeeklySummaryOut"];
export type DayAgenda = S["DayAgendaOut"];
export type MonthlyOverview = S["MonthlyOverviewOut"];
export type TagCount = S["TagCount"];
export type AgendaEntry = Task | CalendarEvent;
export type EventStatus = NonNullable<EventUpdate["status"]>;
export type PendingConfirmation = S["PendingConfirmationOut"];
export type AgentReply = S["AgentReplyOut"];

type Query<Op extends keyof operations> = NonNullable<operations[Op]["parameters"]["query"]>;
export type TaskQuery = Query<"list_tasks">;
export type EventQuery = Query<"list_events">;
export type ReminderQuery = Query<"list_reminders">;
export type RecordQuery = Query<"list_records">;
export type TagKind = NonNullable<Query<"list_tags">["kind"]>;

export class ApiError extends Error {
  /** Set on a 428: the service held the call until the user answers this question. */
  readonly confirmation?: PendingConfirmation;

  constructor(message: string, readonly status: number, body?: unknown) {
    super(message);
    if (status === 428) this.confirmation = (body as S["ConfirmationRequiredOut"]).confirmation;
  }
}

/** The backend's `detail`: a message string, or FastAPI's list of `{msg}` for request-shape errors. */
function detailMessage(error: unknown, response: Response): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((entry) => String((entry as { msg?: unknown }).msg ?? entry)).join("; ");
  }
  return response.status >= 500 ? "Something went wrong on the server." : `Request failed (${response.status}).`;
}

export function messageOf(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}

async function unwrap<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  let result;
  try {
    result = await call;
  } catch {
    throw new ApiError("Cannot reach ProcDay. Is the server running?", 0);
  }
  const { data, error, response } = result;
  if (!response.ok) throw new ApiError(detailMessage(error, response), response.status, error);
  return data as T;
}

const item = (id: number) => ({ params: { path: { item_id: id } } });

/** The service's today ("YYYY-MM-DD"); the UI never takes "today" from the browser's clock. */
export const today = {
  get: async () => (await unwrap(api.GET("/api/today"))).today,
};

export const user = {
  /** The user, or null before first-launch setup. */
  async get(): Promise<User | null> {
    try {
      return await unwrap(api.GET("/api/user"));
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null;
      throw error;
    }
  },
  setUp: (body: S["UserIn"]) => unwrap(api.POST("/api/user", { body })),
};

export const tasks = {
  list: (query: TaskQuery) => unwrap(api.GET("/api/tasks", { params: { query } })),
  create: (body: TaskCreate) => unwrap(api.POST("/api/tasks", { body })),
  update: (id: number, body: TaskUpdate) => unwrap(api.PATCH("/api/tasks/{item_id}", { ...item(id), body })),
  remove: (id: number) => unwrap(api.DELETE("/api/tasks/{item_id}", item(id))),
};

export const events = {
  list: (query: EventQuery) => unwrap(api.GET("/api/events", { params: { query } })),
  create: (body: EventCreate) => unwrap(api.POST("/api/events", { body })),
  update: (id: number, body: EventUpdate) => unwrap(api.PATCH("/api/events/{item_id}", { ...item(id), body })),
  remove: (id: number) => unwrap(api.DELETE("/api/events/{item_id}", item(id))),
};

export const reminders = {
  list: (query: ReminderQuery) => unwrap(api.GET("/api/reminders", { params: { query } })),
  create: (body: ReminderCreate) => unwrap(api.POST("/api/reminders", { body })),
  update: (id: number, body: ReminderUpdate) =>
    unwrap(api.PATCH("/api/reminders/{item_id}", { ...item(id), body })),
  remove: (id: number) => unwrap(api.DELETE("/api/reminders/{item_id}", item(id))),
};

export const records = {
  list: (query: RecordQuery) => unwrap(api.GET("/api/records", { params: { query } })),
  create: (body: RecordCreate) => unwrap(api.POST("/api/records", { body })),
  update: (id: number, body: RecordUpdate) => unwrap(api.PATCH("/api/records/{item_id}", { ...item(id), body })),
  remove: (id: number) => unwrap(api.DELETE("/api/records/{item_id}", item(id))),
};

export const reports = {
  agenda: (start: string, end: string) =>
    unwrap(api.GET("/api/reports/agenda", { params: { query: { start, end } } })),
  dailyAgenda: (start: string, end: string) =>
    unwrap(api.GET("/api/reports/daily-agenda", { params: { query: { start, end } } })),
  weeklySummary: (reference_date?: string) =>
    unwrap(api.GET("/api/reports/weekly-summary", { params: { query: { reference_date } } })),
  monthlyOverview: (year: number, month: number) =>
    unwrap(api.GET("/api/reports/monthly-overview", { params: { query: { year, month } } })),
};

export const units = {
  list: () => unwrap(api.GET("/api/units")),
};

export const tags = {
  list: (kind?: TagKind) => unwrap(api.GET("/api/tags", { params: { query: { kind } } })),
  rename: (name: string, new_name: string) =>
    unwrap(api.PATCH("/api/tags/{name}", { params: { path: { name } }, body: { new_name } })),
};

export const confirmations = {
  /** Run a held call after the user said yes; returns what the held call would have returned. */
  confirm: (token: string) => unwrap(api.POST("/api/confirmations", { body: { token } })),
};

export const assistant = {
  available: async () => (await unwrap(api.GET("/api/assistant"))).available,
  ask: (message: string, conversation_id?: string) =>
    unwrap(api.POST("/api/assistant/messages", { body: { message, conversation_id } })),
  answer: (conversation_id: string, token: string, approve: boolean) =>
    unwrap(api.POST("/api/assistant/confirmations", { body: { conversation_id, token, approve } })),
  end: (conversation_id: string) =>
    unwrap(api.DELETE("/api/assistant/conversations/{conversation_id}", { params: { path: { conversation_id } } })),
};
