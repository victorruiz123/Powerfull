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
  /** The highest counted hour of every day. */
  daily: { date: string; time: string; kw: number }[];
  /** Per meter on a single machine. */
  machines: { name: string; mean_kw: number; max_kw: number; at_peak_kw: number }[];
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
  /** The saving if the measures are left out on each month's highest day. */
  annual_saving_missed_sek: number;
  fit_share: number;
  months: { month: string; partial: boolean; before_kw: number; after_kw: number; saving_sek: number }[];
  kwh_moved_per_year: number;
  kwh_removed_per_year: number;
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
  /** Set when only the power is missing (or was filled in by the user): what the measure does once it is known. */
  planned?: "shift" | "reduce" | null;
  equipment?: string | null;
  /** This much keeps running in the blocked hours; only what is above it is moved. */
  keep_kw?: number | null;
  review?: { verdict: "ok" | "check" | "stop"; reason: string };
  /** Taken out by the safety reviewer: shown, never counted. */
  rejected?: boolean;
  result: Evaluation | null;
}

export interface Finding {
  title: string;
  text: string;
  evidence: string[];
}

/** One of the report's AI agents, and whether it could be reached. */
export interface Agent {
  id: string;
  name: string;
  task: string;
  ok: boolean;
  ran: boolean;
  note: string | null;
}

/** Figures the program works out from the measurements, with no AI involved. */
export interface Insights {
  billed_hours: number;
  billed_mean_kw: number;
  drivers: { name: string; kw: number }[];
  unmetered_kw: number | null;
  /** Mean kW per weekday (Monday first) and clock hour. */
  heatmap: (number | null)[][];
  ramp: null | { from_hour: number; to_hour: number; kw: number; starts: { name: string; kw: number }[] };
  night: null | { kw: number; kwh_per_year: number; share: number; meters: { name: string; kw: number; kwh_per_year: number }[] };
  shaving: { cut_pct: number; kw: number; kwh: number }[];
  peak_kw: number;
  hours_above_90: number;
  hours_above_80: number;
  meters: number;
  days: number;
}

export interface Subscription {
  kw: number;
  file: string;
  quote: string;
  overrun_fee: number | null;
  months: { month: string; peak_kw: number; after_kw: number | null; over_kw: number }[];
  months_over: number;
  months_over_after: number | null;
  max_over_kw: number;
  highest_kw: number;
  highest_after_kw: number | null;
  annual_sek: number | null;
  annual_after_sek: number | null;
}

/** Something to add so that more can be calculated. */
export interface Need {
  id: "machines" | "power" | "unmetered" | "fee" | "year";
  title: string;
  text: string;
  upload: boolean;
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

/** Your usual working day next to the neighbours on the same local grid (example companies). */
export interface LocalGrid {
  name: string;
  companies: string[];
  /** kW per clock hour. */
  you: number[];
  others: number[];
  /** Your day with the ticked measures; null when none are ticked. */
  after: number[] | null;
  busiest_hour: number;
  busy: number[];
  /** Per measure: kW it takes off your use at the grid's busiest hour (negative: adds). */
  relief: Record<string, number>;
  relief_chosen: number;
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
    source: "upload" | "sample" | "sandbox";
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
  needs: Need[];
  insights: Insights | null;
  subscription: Subscription | null;
  local_grid: LocalGrid | null;
  plan: null | {
    summary: string;
    ai: boolean;
    note: string | null;
    measures: Measure[];
    sources: Record<string, { text: string; from: string }>;
    open_questions: string[];
    selected: string[];
    combined: Evaluation;
    findings: Partial<Record<"peaks" | "contract" | "operation", Finding[]>>;
    actions: { now: string[]; plan: string[]; investigate: string[] };
    followup: string[];
    agents: Agent[];
  };
}

async function call(path: string, init?: RequestInit): Promise<State> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error("The server cannot be reached. Is Powerfull still running?");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof body?.detail === "string" ? body.detail : `Something went wrong (${response.status})`);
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
  sandbox: () => send("/api/files/sandbox"),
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
  keepAnswers: (answers: Record<string, string>) => send("/api/answers", { answers }),
  measurePower: (id: string, kw: number) => send("/api/measures/power", { id, kw }),
};
