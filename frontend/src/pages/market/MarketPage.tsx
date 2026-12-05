/** The marketplace: what your power agent suggests you buy or sell, for you to accept or decline. */
import { Check, LoaderCircle, Sparkles, Upload, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { State } from "../../api";
import { Notice, Tag } from "../../components/bits";
import { Button } from "../../components/ui/button";
import { clock, day as shortDay, kw, longDay, num, parseNumber, sek } from "../../format";
import { PATHS } from "../../router";
import { market, type Market, type MarketState, type Suggestion } from "./api";
import Tomorrow from "./Tomorrow";
import "./market.css";

const span = (from: number, to: number) => `${clock(from)}–${to === 24 ? "24:00" : clock(to)}`;
// small amounts are written in full: rounding them to three figures would not add anything
const money = (v: number) => (v < 1000 ? `SEK ${num(v)}` : sek(v));

function Empty({ title, text, children }: { title: string; text: string; children: React.ReactNode }) {
  return (
    <>
      <div className="page-head">
        <h1>Marketplace</h1>
        <p className="lead">Trade spare power with companies on your local grid.</p>
      </div>
      <div className="empty">
        <h2>{title}</h2>
        <p>{text}</p>
        <div className="row">{children}</div>
      </div>
    </>
  );
}

/** The level your agent plans around. An assumption until you set your own. */
function Limit({ data, busy, onSave }: { data: Market; busy: boolean; onSave: (kw: number | null) => void }) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState("");
  const typed = parseNumber(value);

  if (editing) {
    return (
      <form className="mk-limit" onSubmit={(e) => {
        e.preventDefault();
        if (typed > 0) {
          onSave(typed);
          setEditing(false);
        }
      }}>
        <label className="field">Your power limit in kW
          <input type="text" inputMode="decimal" value={value} autoFocus onChange={(e) => setValue(e.target.value)} />
        </label>
        <Button type="submit" size="sm" disabled={busy || !(typed > 0)}>Save</Button>
        {data.limit.own && (
          <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => { onSave(null); setEditing(false); }}>
            Use {kw(data.limit.assumed_kw)}
          </Button>
        )}
        <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(false)}>Cancel</Button>
      </form>
    );
  }
  return (
    <p className="small">
      Planned around a power limit of <strong>{kw(data.limit.kw)}</strong>
      {data.limit.own ? ", set by you. " : ", assumed to be a tenth below your usual monthly peak. "}
      <Button variant="link" size="inline" onClick={() => { setValue(String(data.limit.kw)); setEditing(true); }}>Change</Button>
    </p>
  );
}

/** One suggestion as one sentence, why, and the person's yes or no. */
function Trade({ trade, busy, marked, onDecide }: {
  trade: Suggestion;
  busy: boolean;
  marked: boolean;
  onDecide: (decision: Suggestion["decision"]) => void;
}) {
  const buy = trade.kind === "buy";
  const decided = trade.decision;
  const what = `${kw(trade.kw)} ${buy ? "from" : "to"} ${trade.company}`;
  const price = <strong className={buy ? "" : "mk-earn"}>{money(trade.sek)}</strong>;
  const name = `${buy ? "buy" : "sell"} ${kw(trade.kw)}, ${span(trade.from, trade.to)}`;
  return (
    <li id={trade.id} className={`mk-trade mk-${trade.kind} ${decided ? `is-${decided}` : ""} ${marked ? "is-marked" : ""}`}>
      <div className="mk-when">
        <strong>{clock(trade.from)}</strong>
        <span>to {trade.to === 24 ? "24:00" : clock(trade.to)}</span>
        <b className={`mk-kind mk-kind-${trade.kind}`}>{buy ? "Buy" : "Sell"}</b>
      </div>
      <div className="mk-what">
        <h3>
          {trade.by !== "ai" ? (
            <>Suggested: {buy ? "buy" : "sell"} {what} for {price}</>
          ) : trade.recommend ? (
            <>Your AI agent suggests you {buy ? "buy" : "sell"} {what} for {price}</>
          ) : (
            <>Your AI agent advises against {buy ? "buying" : "selling"} {what} for {price}</>
          )}
        </h3>
        <p>{trade.reason}</p>
      </div>
      <div className="mk-side">
        {decided ? (
          <>
            <span className={`tag ${decided === "declined" ? "plain" : buy ? "simulated" : "good"}`}>
              {decided === "accepted" ? <Check size={14} /> : <X size={14} />}
              {decided === "accepted" ? "Accepted" : "Declined"}
            </span>
            <Button variant="link" size="inline" className="small" disabled={busy} onClick={() => onDecide(null)}>Undo</Button>
          </>
        ) : (
          <>
            <Button variant="outline" disabled={busy} onClick={() => onDecide("declined")} aria-label={`Decline: ${name}`}>
              Decline
            </Button>
            <Button disabled={busy} onClick={() => onDecide("accepted")} aria-label={`Accept: ${name}`}>Accept</Button>
          </>
        )}
      </div>
    </li>
  );
}

function Neighbours({ data }: { data: Market }) {
  const buying = data.suggestions.filter((t) => t.kind === "buy");
  return (
    <section>
      <div className="panel-head">
        <h2 className="section-title">Companies on your grid</h2>
        <Tag kind="invented">Invented examples</Tag>
      </div>
      <ul className="mk-companies panel">
        {data.neighbours.map((n) => {
          // what it can offer matters in the hours you are short
          const offers = buying
            .map((t) => ({ t, spare: Math.min(...n.spare.slice(t.from, t.to)) }))
            .filter((o) => o.spare >= 5);
          return (
            <li key={n.id}>
              <div>
                <strong>{n.name}</strong>
                <div className="small">{n.sector}, power limit {kw(n.limit_kw)}</div>
              </div>
              <div>
                <div className="small">Asks to buy</div>
                {n.wants.length
                  ? n.wants.map((w) => <div key={w.from}>Up to {kw(w.kw)}, {span(w.from, w.to)}</div>)
                  : <div>Nothing this day</div>}
              </div>
              <div>
                <div className="small">Offers you</div>
                {offers.length
                  ? offers.map((o) => <div key={o.t.id}>Up to {kw(o.spare)}, {span(o.t.from, o.t.to)}</div>)
                  : <div>{buying.length ? "No spare room when you need it" : "You need none this day"}</div>}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default function MarketPage({ state, busy: loading, onExample }: {
  state: State | null;
  busy: boolean;
  onExample: () => void;
}) {
  const [data, setData] = useState<MarketState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [marked, setMarked] = useState<string | null>(null);
  const asked = useRef<string | null>(null);

  const load = useCallback(async (call: () => Promise<MarketState>) => {
    setError(null);
    try {
      setData(await call());
    } catch (e) {
      setError((e as Error).message);
      // what is shown may be old: fetch it again, quietly
      market.state().then(setData).catch(() => {});
    }
  }, []);

  // the data on the server changes when files are added or the example is loaded
  useEffect(() => {
    if (!loading) load(market.state);
  }, [load, loading, state?.data?.confirmed, state?.data?.source]);

  const ready = data?.ready ? data : null;
  const key = ready ? ready.suggestions.map((t) => `${t.id}-${t.kw}`).join("|") : null;

  const review = useCallback(() => {
    setThinking(true);
    load(market.agent).finally(() => setThinking(false));
  }, [load]);

  // the agent looks each set of suggestions over once
  useEffect(() => {
    if (!ready) asked.current = null;
    if (ready?.agent !== "pending" || asked.current === key) return;
    asked.current = key;
    review();
  }, [ready, key, review]);

  const act = async (call: () => Promise<MarketState>) => {
    setBusy(true);
    await load(call);
    setBusy(false);
  };

  const pick = (id: string) => {
    setMarked(id);
    document.getElementById(id)?.scrollIntoView({ block: "center", behavior: "smooth" });
  };

  if (!data) {
    return error
      ? <Empty title="The marketplace could not load" text={error}><Button onClick={() => load(market.state)}>Try again</Button></Empty>
      : <div className="stack" aria-hidden="true"><div className="skeleton" /><div className="skeleton" style={{ minHeight: 320 }} /></div>;
  }

  if (!data.ready) {
    if (data.reason) {
      return (
        <Empty title="Tomorrow cannot be forecast from this data" text={data.reason}>
          <Button asChild><a href={PATHS.data}>Add more data</a></Button>
        </Empty>
      );
    }
    return (
      <Empty
        title={data.has_data ? "Approve how your files were read" : "Upload your electricity data first"}
        text={data.has_data
          ? "Your agent plans trades from your meter readings, once you have checked that they were read correctly."
          : "Your agent plans trades from your meter readings. Upload them, or try the example company."}>
        <Button asChild><a href={PATHS.data}><Upload />{data.has_data ? "Check your data" : "Upload your data"}</a></Button>
        {!data.has_data && <Button variant="outline" disabled={loading} onClick={onExample}>Try the example company</Button>}
      </Empty>
    );
  }

  const weekday = longDay(data.date).split(" ")[0];
  const when = data.is_tomorrow ? "tomorrow" : weekday;
  const advised = data.suggestions.filter((t) => t.recommend);
  const accepted = data.suggestions.filter((t) => t.decision === "accepted");
  const total = (list: Suggestion[], kind: Suggestion["kind"]) => list.filter((t) => t.kind === kind).reduce((sum, t) => sum + t.sek, 0);
  const open = data.suggestions.filter((t) => t.decision !== "declined");
  const count = data.suggestions.length;
  const waiting = data.suggestions.filter((t) => !t.decision).length;
  const byAi = data.agent === "ai";
  const trades = count === 1 ? "trade" : "trades";

  return (
    <>
      <div className="page-head">
        <h1>Marketplace</h1>
        <p className="lead">
          {data.is_tomorrow ? "Tomorrow, " : "Next working day: "}{longDay(data.date)}, on {data.grid.name}.
        </p>
      </div>

      {error && <Notice tone="bad" role="alert">{error}</Notice>}
      {data.note && (
        <Notice tone="warn">
          {data.note}{" "}
          <Button variant="link" size="inline" disabled={busy || thinking} onClick={review}>Try again</Button>
        </Notice>
      )}

      <section className="verdict mk-summary">
        <div className="verdict-head">
          <h2 aria-live="polite">
            {!count
              ? `Nothing worth trading ${when === "tomorrow" ? when : `on ${when}`}.`
              : `${byAi ? "Your AI agent found" : "We found"} ${count} ${trades} ${when === "tomorrow" ? when : `for ${when}`}.`}
          </h2>
          {thinking ? (
            <p className="mk-thinking" role="status"><LoaderCircle className="spin" aria-hidden="true" />Your AI agent is looking over the trades…</p>
          ) : (
            <p className="small">
              {!count
                ? "You are neither short of power room nor able to cover what a neighbour lacks."
                : `${byAi && advised.length < count ? `It recommends ${advised.length} of them. ` : ""}${waiting
                    ? `${waiting} ${waiting === 1 ? "is" : "are"} waiting for your answer. Nothing happens until you accept.`
                    : "You have answered them all."}`}
              {!data.ai_enabled && count > 0 && " The AI is not set up, so fixed rules wrote these."}
            </p>
          )}
          <Limit data={data} busy={busy} onSave={(value) => { asked.current = null; act(() => market.limit(value)); }} />
          {data.agent === "ask" && !thinking && (
            <div className="mk-ask">
              <Button size="sm" disabled={busy} onClick={review}><Sparkles />Ask your AI agent</Button>
              <span className="small">Your forecast peaks and these trades are then sent to Google Gemini.</span>
            </div>
          )}
        </div>
        {count > 0 && (
          <dl className="verdict-figures">
            {(["sell", "buy"] as const).map((kind) => (
              <div key={kind} className={kind === "sell" ? "is-good" : ""}>
                <dt>{kind === "sell" ? (waiting ? "You can earn" : "You earn") : waiting ? "You would pay" : "You pay"}</dt>
                <dd className="verdict-value">{money(total(open, kind))}</dd>
                <dd className="small">{money(total(accepted, kind))} accepted so far</dd>
              </div>
            ))}
          </dl>
        )}
      </section>

      <Tomorrow data={data} day={data.is_tomorrow ? "tomorrow" : weekday} onPick={pick} />

      {data.suggestions.length > 0 && (
        <section>
          <h2 className="section-title">Trades {data.is_tomorrow ? "tomorrow" : `on ${weekday}`}</h2>
          <ul className="mk-trades">
            {data.suggestions.map((t) => (
              <Trade key={t.id} trade={t} busy={busy} marked={marked === t.id}
                onDecide={(decision) => act(() => market.decide(t.id, decision))} />
            ))}
          </ul>
        </section>
      )}

      <Neighbours data={data} />

      <p className="small">
        {data.notice} Your forecast uses working days from {shortDay(data.you.from)} to {shortDay(data.you.to)}; public holidays
        are not considered.{" "}
        {data.ai_enabled && "When the agent looks over the trades, your forecast peaks and the trades are sent to Google Gemini."}
      </p>
    </>
  );
}
