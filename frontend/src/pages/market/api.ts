/** The marketplace. Every figure is calculated by the server (backend/energy/localgrid.py). */

/** Times are clock hours: `from` up to, not including, `to`. */
export interface Window {
  from: number;
  to: number;
  kw: number;
}

export interface Suggestion extends Window {
  id: string;
  kind: "buy" | "sell";
  company_id: string;
  company: string;
  /** SEK per kW and hour, assumed. */
  price: number;
  sek: number;
  /** The most you are expected to draw in these hours. */
  your_high_kw: number;
  /** What the other company has to spare, or lacks. */
  their_kw: number;
  grid_busy: boolean;
  reason: string;
  /** Who wrote the reason. */
  by: "ai" | "program";
  recommend: boolean;
  decision: "accepted" | "declined" | null;
}

export interface Neighbour {
  id: string;
  name: string;
  sector: string;
  limit_kw: number;
  price: number;
  /** Hours when it asks to buy. */
  wants: Window[];
  /** kW it can spare, per hour. */
  spare: number[];
}

export interface Market {
  ready: true;
  date: string;
  is_tomorrow: boolean;
  grid: { name: string; total: number[]; capacity: number; busy: number[] };
  limit: { kw: number; assumed_kw: number; own: boolean };
  you: { typical: number[]; high: number[]; days: number; from: string; to: string };
  neighbours: Neighbour[];
  suggestions: Suggestion[];
  /** "ai": the agent has looked them over. "pending": it is about to. "ask": when you say so. "off": it is not used. */
  agent: "ai" | "pending" | "ask" | "off";
  ai_enabled: boolean;
  note: string | null;
  notice: string;
}

export type MarketState = Market | { ready: false; reason: string | null; has_data: boolean };

async function call(path: string, body?: unknown): Promise<MarketState> {
  let response: Response;
  try {
    response = await fetch(`/api/market${path}`, body === undefined ? undefined : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server cannot be reached. Is Powerfull still running?");
  }
  const reply = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof reply?.detail === "string" ? reply.detail : `Something went wrong (${response.status})`);
  }
  if (typeof reply?.ready !== "boolean") throw new Error("Restart Powerfull: it is running an older version.");
  return reply as MarketState;
}

export const market = {
  state: () => call(""),
  agent: () => call("/agent", {}),
  decide: (id: string, decision: Suggestion["decision"]) => call("/decide", { id, decision }),
  limit: (kw: number | null) => call("/limit", { kw }),
};
