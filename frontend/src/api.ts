export interface Month {
  month: string;
  billed_kw: number;
  peak_kw: number;
  peak_time: string;
  days: number;
  partial: boolean;
  fee_sek: number;
}

export interface Level {
  cut_pct: number;
  kw_cut: number;
  annual_saving_sek: number;
  hours_per_month: number;
  longest_run_h: number;
}

export interface Overview {
  start: string;
  end: string;
  days: number;
  total_kwh: number;
  peak_kw: number;
  peak_time: string;
  base_kw: number;
  months: Month[];
  annual_fee_sek: number;
  full_months: number;
  profile: { weekday: (number | null)[]; weekend: (number | null)[] };
  top_hours: { time: string; kw: number; machines: Record<string, number>; unmetered_kw: number | null }[];
  max_interval_kw: number;
  interval_minutes: number;
}

export interface Evaluation {
  annual_saving_sek: number;
  avg_peak_cut_kw: number;
  fit_share: number;
  months: { month: string; partial: boolean; before_kw: number; after_kw: number; saving_sek: number }[];
  peak_day: { date: string; before: (number | null)[]; after: (number | null)[] };
}

export interface Measure {
  id: string;
  title: string;
  why: string;
  how: string[];
  check_first: string[];
  type: "shift" | "reduce" | "advice";
  column: string | null;
  kw: number | null;
  kw_source: "data" | "answer" | "document" | null;
  /** Ids in plan.sources: what the measure rests on. */
  evidence: string[];
  effort: "low" | "medium" | "high" | null;
  days: "weekdays" | "all";
  block: [number, number] | null;
  move: [number, number] | null;
  not_calculated: string | null;
  result: Evaluation | null;
}

export interface Tariff {
  fee: number;
  basis: "max" | "top3";
  window: "all" | "weekdays_6_22";
}

export type Location = "se" | "other" | "unknown";

export interface Column {
  name: string;
  role: "time" | "clock" | "total" | "machine" | "unused" | "excluded" | "text";
  reason: string;
  selectable: boolean;
  sample: string[];
}

export interface Mapping {
  sheet: string | null;
  time_column: string;
  total_column: string | null;
  unit: string | null;
  machines: string[];
  label: "start" | "end";
  date_order: "dmy" | "mdy" | null;
}

export interface Stats {
  rows: number;
  start: string;
  end: string;
  interval_minutes: number;
  max_interval_kwh: number;
  max_interval_kw: number;
  max_interval_time: string;
  max_hourly_kw: number;
  total_kwh: number;
  mean_kw: number;
}

/** How one measurement file was read, for the user to confirm or correct. */
export interface Reading {
  mapping: Mapping;
  columns: Column[];
  time_columns: string[];
  sheets: string[];
  units: string[];
  questions: string[];
  notes: string[];
  label_why: string;
  preview: { written: string; start: string | null; minutes: number; value: string | null; kw: number | null }[];
  interval_minutes: number;
  stats: Stats | null;
  suggestion: null | { total_column: string | null; unit: string | null; label: "start" | "end" | null; explanation: string };
}

export type Role = "main" | "part" | "off";

export interface FileInfo {
  id: number;
  name: string;
  origin: string;
  size: number;
  kind: "measurement" | "document" | "image" | "unreadable";
  note: string;
  role: Role | "ask" | "pending" | null;
  role_why: string | null;
  /** Has text or pictures that the AI has not read yet. */
  unread: boolean;
  document: null | { type: string; about_company: boolean; summary: string; facts: number };
  reading: Reading | null;
}

export interface Fact {
  id: string;
  file: string;
  category: "equipment" | "operation" | "constraint" | "tariff" | "site" | "other";
  statement: string;
  quote: string;
  verified: boolean;
  problem: string;
  use: boolean;
}

/** All measurement files put together. */
export interface Combined {
  ready: boolean;
  questions: string[];
  checks: { level: "error" | "warn" | "info" | "ok"; text: string }[];
  notes: string[];
  total_column: string | null;
  unit: string | null;
  interval_minutes: number | null;
  stats: Stats | null;
  files: number;
}

export interface State {
  ai: { enabled: boolean; model: string | null; notice: string; document_notice: string };
  claude: { enabled: boolean; model: string | null; notice: string };
  tariff: Tariff;
  own_fee: boolean;
  /** Set when the fee was read from the company's own bill. */
  tariff_source: null | { file: string; quote: string };
  /** What must be said next to every amount of money. */
  assumptions: string[];
  /** Things that could not be taken in. */
  problems: string[];
  data: null | {
    source: "upload" | "sample";
    confirmed: boolean;
    location: Location | null;
    suggested_location: null | { value: Location; file: string; quote: string };
    files: FileInfo[];
    unread: number;
    facts: Fact[];
    combined: Combined | null;
    overview: Overview | null;
    levels: Level[] | null;
  };
  interview: null | {
    intro: string;
    ai: boolean;
    note: string | null;
    questions: { id: string; question: string; why: string; example: string }[];
  };
  answers: Record<string, string>;
  feedback: string[];
  plan: null | {
    summary: string;
    ai: boolean;
    note: string | null;
    measures: Measure[];
    sources: Record<string, { text: string; from: string }>;
    open_questions: string[];
    selected: string[];
    combined: Evaluation;
  };
}

async function call(path: string, init?: RequestInit): Promise<State> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error("Kan inte nå servern. Är den startad?");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof body?.detail === "string" ? body.detail : `Något gick fel (${response.status})`);
  }
  return body as State;
}

const send = (path: string, body: unknown = {}, method = "POST") =>
  call(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  state: () => call("/api/state"),
  upload: (file: File) =>
    call(`/api/files?filename=${encodeURIComponent(file.name)}`, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: file,
    }),
  sample: () => send("/api/files/sample"),
  remove: (id: number) => send(`/api/files/${id}`, {}, "DELETE"),
  mapping: (id: number, changes: Partial<Mapping> & { role?: Role | null }) => send(`/api/files/${id}/mapping`, changes),
  interpret: (id: number) => send(`/api/files/${id}/interpret`),
  readDocuments: () => send("/api/documents/read", { consent: true }),
  fact: (id: string, use: boolean) => send("/api/facts", { id, use }),
  confirm: (location: Location) => send("/api/data/confirm", { location }),
  unconfirm: () => send("/api/data/unconfirm"),
  reset: () => send("/api/data", {}, "DELETE"),
  tariff: (tariff: Tariff, own?: boolean) => send("/api/tariff", { ...tariff, own }),
  questions: () => send("/api/questions"),
  plan: (answers: Record<string, string>, feedback = "") => send("/api/plan", { answers, feedback }),
  select: (selected: string[]) => send("/api/select", { selected }),
};
