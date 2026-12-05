import { api, type State } from "../api";
import type { Run } from "../App";
import { Chart } from "../charts";
import { clock, day, dayTime, energy, kr, kw, month, shortName } from "../format";
import Assumptions from "./Assumptions";
import CheckData from "./CheckData";
import Dropzone from "./Dropzone";

export default function DataStep({ state, run, busy, onNext }: { state: State; run: Run; busy: boolean; onNext: () => void }) {
  const data = state.data;

  if (!data) {
    return (
      <main className="stack">
        <div>
          <h1>Ladda upp era underlag</h1>
          <p>
            Börja med elförbrukningen <strong>timme för timme</strong> (eller kvart för kvart), helst 12 månader.
            Den brukar gå att ladda ner under ”Mina sidor” hos ert elnätsbolag.
          </p>
          <p>
            Lägg gärna till elnätsfakturor, maskinlistor, scheman, bilder på märkskyltar och egna anteckningar.
            Ju mer ni laddar upp, desto färre frågor får ni.
          </p>
        </div>
        <Dropzone run={run} busy={busy} />
        <div className="row">
          <button onClick={() => run(api.sample, "Hämtar exempeldata…")} disabled={busy}>Testa med exempeldata</button>
          <span className="small">Verklig mätdata från en fabrik på Irland, maj–december 2025.</span>
        </div>
        {state.problems.map((p) => <div key={p} className="notice warn">{p}</div>)}
        <details>
          <summary>Hur ska mätfilen se ut?</summary>
          <p>En kolumn med datum och tid och en med förbrukning. Har ni mätare på enskilda maskiner kan de ligga i egna kolumner.</p>
          <pre>{`Tidpunkt;Total förbrukning (kWh);Kompressor (kWh)
2025-01-07 06:00;182,4;21,0
2025-01-07 07:00;305,9;44,5`}</pre>
        </details>
      </main>
    );
  }

  if (!data.confirmed || !data.overview) return <CheckData state={state} run={run} busy={busy} />;

  const o = data.overview;
  const combined = data.combined!;
  const used = data.facts.filter((f) => f.use).length;
  const top = o.top_hours[0];
  return (
    <main className="stack">
      <div>
        <h1>Det här hittade vi</h1>
        <div className="small">
          {data.source === "sample" ? "Exempeldata (fabrik på Irland, inte ert företag)" : data.files.length === 1 ? data.files[0].name : `${data.files.length} filer`}
          {" "}· {day(o.start)} – {day(o.end)} · {o.days} dagar
        </div>
        <div className="small">
          Total förbrukning: {combined.total_column}, {o.interval_minutes}-minutersvärden.
          {used > 0 && ` ${used} uppgifter ur era underlag används.`}{" "}
          <button className="link" disabled={busy} onClick={() => run(api.unconfirm, "Öppnar…")}>Ändra underlaget</button>
        </div>
      </div>

      {state.problems.map((p) => <div key={p} className="notice warn">{p}</div>)}
      {combined.checks.filter((c) => c.level === "warn").map((c) => <div key={c.text} className="notice warn">{c.text}</div>)}
      {o.full_months < 12 && (
        <div className="notice">Datan täcker {o.full_months} hela månader. Siffror ”per år” räknas upp från dem och tar inte hänsyn till säsong.</div>
      )}
      <Assumptions state={state} />

      <div className="tiles">
        <div className="card tile">
          <div className="label">Högsta effekttopp (timme)</div>
          <div className="value">{kw(o.peak_kw)}</div>
          <div className="small">{dayTime(o.peak_time)}{o.interval_minutes < 60 && ` · högsta enskilda mätperiod ${kw(o.max_interval_kw)}`}</div>
        </div>
        <div className="card tile">
          <div className="label">Effektavgift per år, {state.assumptions.length ? "räkneexempel" : "ungefär"}</div>
          <div className="value">{kr(o.annual_fee_sek)}</div>
          <div className="small">med {state.tariff.fee} kr per kW och månad (ändras i nästa steg)</div>
        </div>
        <div className="card tile">
          <div className="label">Förbrukning i perioden</div>
          <div className="value">{energy(o.total_kwh)}</div>
          <div className="small">grundlast ca {kw(o.base_kw)}</div>
        </div>
      </div>

      <Chart title="Högsta effekt varje månad" subtitle="Det är de här topparna ni betalar effektavgift för."
        kind="column" xName="Månad" x={o.months.map((m) => month(m.month))}
        series={[{ name: "Högsta effekt", values: o.months.map((m) => m.peak_kw) }]} />

      <Chart title="En vanlig dag" subtitle="Typisk effekt för varje timme."
        kind="line" xName="Klockslag" x={o.profile.weekday.map((_, h) => clock(h))}
        series={[{ name: "Vardag", values: o.profile.weekday }, { name: "Helg", values: o.profile.weekend }]} />

      {Object.keys(top.machines).length > 0 && (
        <section className="card">
          <h2>Vad drog el vid den högsta toppen?</h2>
          <div className="small">{dayTime(top.time)}, totalt {kw(top.kw)}</div>
          <table>
            <tbody>
              {Object.entries(top.machines).sort((a, b) => b[1] - a[1]).map(([name, value]) => (
                <tr key={name}><td>{shortName(name)}</td><td className="n">{kw(value)}</td></tr>
              ))}
              {top.unmetered_kw != null && <tr><td>Övrigt (har ingen egen mätare)</td><td className="n">{kw(top.unmetered_kw)}</td></tr>}
            </tbody>
          </table>
        </section>
      )}

      <Dropzone run={run} busy={busy} compact />

      <div className="stack tight">
        <div className="small">{state.ai.enabled ? state.ai.notice : "Ingen AI-nyckel finns: ni får standardfrågor och ren sifferanalys."}</div>
        <div><button className="primary" onClick={onNext} disabled={busy}>Nästa: svara på frågor →</button></div>
      </div>
    </main>
  );
}
