import { useState } from "react";
import { api, type Measure, type State } from "../api";
import type { Run } from "../App";
import { Chart } from "../charts";
import { clock, day, kr, kw, month, num, shortName } from "../format";
import Assumptions from "./Assumptions";

const hours = ([from, to]: [number, number]) => `kl. ${clock(from)}–${clock(to)}`;

const EFFORT = { low: "liten", medium: "medelstor", high: "stor" };
type Sources = Record<string, { text: string; from: string }>;

/** Say in words exactly what was calculated, so it can be checked against reality. */
function basis(m: Measure, sources: Sources): string {
  const fact = m.evidence.find((id) => id.startsWith("F"));
  const origin = m.kw_source === "document" && fact && sources[fact] ? `enligt ${sources[fact].from}` : "er uppgift";
  const load = m.column ? `Uppmätt förbrukning för ${shortName(m.column)}` : `${num(m.kw)} kW (${origin})`;
  const when = `${hours(m.block!)} ${m.days === "weekdays" ? "på vardagar" : "alla dagar"}`;
  const what = m.type === "shift" ? `flyttas från ${when} till ${hours(m.move!)}` : `tas bort ${when}`;
  const assumption = m.column ? "" : " Förutsätter att den i dag går hela den tiden.";
  return `${load} ${what}.${assumption}`;
}

function Saving({ measure }: { measure: Measure }) {
  if (!measure.result) return <span className="badge">Inte uträknad</span>;
  const value = measure.result.annual_saving_sek;
  if (value >= 500) return <span className="badge good">ca {kr(value)} per år</span>;
  if (value <= -500) return <span className="badge bad">Gör inte så här: {kr(value)} per år</span>;
  return <span className="badge">Ingen märkbar vinst</span>;
}

/** Measures that save money first, then advice, then what the calculation argues against. */
const rank = (m: Measure) => {
  const saving = m.result?.annual_saving_sek;
  if (saving == null) return 0;
  return saving >= 500 ? saving : saving <= -500 ? -2 : -1;
};

export default function ResultStep({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const [feedback, setFeedback] = useState("");
  const plan = state.plan!;
  const data = state.data!;
  const o = data.overview!;
  const estimate = state.assumptions.length ? "räkneexempel" : "uppskattning";
  const combined = plan.combined;
  const chosen = plan.measures.filter((m) => m.result && plan.selected.includes(m.id));

  const toggle = (id: string, on: boolean) =>
    run(() => api.select(on ? [...plan.selected, id] : plan.selected.filter((s) => s !== id)), "Räknar om…");

  const recalculate = async () => {
    if (await run(() => api.plan(state.answers, feedback), "AI:n gör ett nytt förslag…")) {
      setFeedback("");
      window.scrollTo({ top: 0 });
    }
  };

  return (
    <main className="stack">
      <h1>Så kan ni kapa topparna</h1>
      {data.source === "sample" && <div className="notice warn">Det här bygger på exempeldata, inte på ert företag.</div>}
      {plan.note && <div className="notice warn">{plan.note}</div>}
      <Assumptions state={state} />

      <div className="tiles">
        <div className="card tile"><div className="label">Effektavgift i dag, per år ({estimate})</div><div className="value">{kr(o.annual_fee_sek)}</div><div className="small">högsta topp {kw(o.peak_kw)}</div></div>
        <div className="card tile hero"><div className="label">Möjlig besparing, per år ({estimate})</div><div className="value">{chosen.length ? kr(combined.annual_saving_sek) : "–"}</div><div className="small">valda åtgärder: {chosen.length}, räknade tillsammans</div></div>
        <div className="card tile"><div className="label">Månadstoppen sänks i snitt</div><div className="value">{chosen.length ? kw(combined.avg_peak_cut_kw) : "–"}</div><div className="small">uppskattning, inte uppmätt</div></div>
      </div>

      {plan.summary && <div className="card"><p>{plan.summary}</p></div>}

      {plan.measures.length > 0 && <h2>Åtgärder</h2>}
      {[...plan.measures].sort((a, b) => rank(b) - rank(a)).map((m) => (
        <section className="card" key={m.id}>
          <div className="spread">
            <h3>{m.title}</h3>
            <Saving measure={m} />
          </div>
          {m.effort && <div className="small">Insats för er: {EFFORT[m.effort]} (AI:ns bedömning)</div>}
          <p>{m.why}</p>
          {m.how.length > 0 && (<><h4>Så gör ni</h4><ul>{m.how.map((s) => <li key={s}>{s}</li>)}</ul></>)}
          {m.check_first.length > 0 && (<><h4>Kontrollera först</h4><ul>{m.check_first.map((s) => <li key={s}>{s}</li>)}</ul></>)}
          {m.result ? (
            <>
              {m.result.annual_saving_sek <= -500 && (
                <p>Enligt er mätdata skulle den här ändringen skapa en ny, högre topp. Därför är den inte medräknad.</p>
              )}
              <p className="small">Räknat så här: {basis(m, plan.sources)}</p>
              {m.result.fit_share < 0.95 && (
                <p className="small">
                  Bara {num(m.result.fit_share * 100)} % får plats i de nya timmarna, eftersom lasten inte kan dra mer än
                  den gör som mest. Resten räknas som kvar.
                </p>
              )}
              <label className="check">
                <input type="checkbox" checked={plan.selected.includes(m.id)} disabled={busy} onChange={(e) => toggle(m.id, e.target.checked)} />
                Räkna med i totalen
              </label>
            </>
          ) : (
            <p className="small">{m.not_calculated ?? "Den här åtgärden går inte att räkna på med timvärden."}</p>
          )}
          {m.evidence.length > 0 && (
            <details>
              <summary>Det här bygger den på</summary>
              <ul className="small">
                {m.evidence.filter((id) => plan.sources[id]).map((id) => (
                  <li key={id}>{plan.sources[id].text} <em>({plan.sources[id].from})</em></li>
                ))}
              </ul>
            </details>
          )}
        </section>
      ))}

      {chosen.length > 0 && (
        <Chart title={`Dagen med er högsta topp, ${day(combined.peak_day.date)}`} subtitle="Så hade den sett ut med de valda åtgärderna."
          kind="line" xName="Klockslag" x={combined.peak_day.before.map((_, h) => clock(h))}
          series={[{ name: "Som det var", values: combined.peak_day.before }, { name: "Med åtgärderna", values: combined.peak_day.after }]} />
      )}

      {chosen.length > 0 && (
        <details>
          <summary>Månad för månad</summary>
          <table>
            <thead><tr><th>Månad</th><th className="n">Debiterad topp i dag</th><th className="n">Med åtgärderna</th><th className="n">Besparing</th></tr></thead>
            <tbody>
              {combined.months.map((m) => (
                <tr key={m.month}>
                  <td>{month(m.month)}{m.partial ? " (inte hel månad)" : ""}</td>
                  <td className="n">{kw(m.before_kw)}</td><td className="n">{kw(m.after_kw)}</td><td className="n">{kr(m.saving_sek)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}

      <details open={plan.measures.length === 0}>
        <summary>Vad är det värt att sänka toppen ett visst antal procent?</summary>
        <table>
          <thead><tr><th>Sänkning</th><th className="n">Värt per år</th><th className="n">Timmar per månad över gränsen</th><th className="n">Längsta pass</th></tr></thead>
          <tbody>
            {data.levels!.map((l) => (
              <tr key={l.cut_pct}>
                <td>{l.cut_pct} % (ca {kw(l.kw_cut)})</td><td className="n">{kr(l.annual_saving_sek)}</td>
                <td className="n">{num(l.hours_per_month)}</td><td className="n">{l.longest_run_h} h</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="small">Förutsätter att all förbrukning över gränsen kan undvikas eller flyttas utan att det skapar en ny topp.</p>
      </details>

      {plan.open_questions.length > 0 && (
        <section className="card">
          <h2>AI:n skulle behöva veta mer om</h2>
          <ul>{plan.open_questions.map((q) => <li key={q}>{q}</li>)}</ul>
        </section>
      )}

      {state.ai.enabled && (
        <section className="card">
          <h2>Stämmer något inte, eller vill ni lägga till något?</h2>
          <textarea rows={3} maxLength={2000} value={feedback} onChange={(e) => setFeedback(e.target.value)}
            placeholder="T.ex. Ugnen kan inte flyttas, men truckladdningen (40 kW) kan gå på natten." />
          <div><button className="primary" disabled={busy} onClick={recalculate}>Gör ett nytt förslag</button></div>
        </section>
      )}

      <p className="small">
        Beloppen är uppskattningar från er mätdata och den effektavgift ni angav, inte garanterade besparingar. Att flytta
        förbrukning sänker effektavgiften men inte antalet kilowattimmar. Appen styr ingen utrustning. Kontrollera
        säkerhet och produktionskrav innan något ändras.
      </p>
    </main>
  );
}
