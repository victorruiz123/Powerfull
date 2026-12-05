import { useEffect, useState } from "react";
import { api, type Location, type State } from "../api";
import type { Run } from "../App";
import { day, dayTime, exact } from "../format";
import Dropzone from "./Dropzone";
import Facts from "./Facts";
import FileList from "./FileList";
import FileReading from "./FileReading";

const ICONS = { error: "✕", warn: "!", info: "i", ok: "✓" };
const LOCATIONS: [Location, string][] = [["se", "Sverige"], ["other", "Ett annat land"], ["unknown", "Vet inte"]];

/** Shown before anything is analysed: what the files are and how they were read, to confirm or correct. */
export default function CheckData({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const data = state.data!;
  const combined = data.combined;
  const stats = combined?.stats;
  const found = data.suggested_location;
  const known = data.location ?? found?.value ?? null;
  const [location, setLocation] = useState<Location | null>(known);
  useEffect(() => setLocation(known), [known]);

  const measurements = data.files.filter((f) => f.kind === "measurement");
  // shown open: a single file, and files where something has to be done. The rest are folded away together.
  const needsHelp = measurements.filter(
    (f) => measurements.length === 1 || f.role === "pending" || f.reading!.questions.length > 0);
  const settled = measurements.filter((f) => !needsHelp.includes(f));
  const readingOf = (file: (typeof measurements)[number], open: boolean) => (
    <details open={open}>
      <summary><strong>Så har vi tolkat {file.name}</strong></summary>
      <FileReading file={file} state={state} run={run} busy={busy} />
    </details>
  );

  return (
    <main className="stack">
      <div>
        <h1>Kontrollera underlaget</h1>
        <div className="small">{data.source === "sample" && "Exempeldata (fabrik på Irland, inte ert företag)."}</div>
        <p>Vi räknar inga kronbelopp förrän ni har godkänt det här.</p>
      </div>

      {state.problems.map((p) => <div key={p} className="notice warn">{p}</div>)}

      {combined && combined.questions.length > 0 && (
        <div className="notice warn" role="status">
          <strong>Vi behöver er hjälp:</strong>
          <ul>{combined.questions.map((q) => <li key={q}>{q}</li>)}</ul>
        </div>
      )}
      {!measurements.length && (
        <div className="notice warn" role="status">
          <strong>Vi saknar mätdata.</strong> Ladda upp elförbrukningen timme för timme (eller kvart för kvart). Den brukar
          finnas under ”Mina sidor” hos ert elnätsbolag.
        </div>
      )}

      <FileList state={state} run={run} busy={busy} />
      <Dropzone run={run} busy={busy} compact />
      <Facts state={state} run={run} busy={busy} />

      {needsHelp.map((file) => (
        <section className="card" key={file.id}>{readingOf(file, true)}</section>
      ))}
      {settled.length > 0 && (
        <section className="card">
          <details>
            <summary>Visa hur {settled.length === 1 ? "mätfilen" : `de ${settled.length} mätfilerna`} har tolkats</summary>
            <div className="stack">{settled.map((file) => <div key={file.id}>{readingOf(file, false)}</div>)}</div>
          </details>
        </section>
      )}

      {stats && (
        <section className="card">
          <h2>Det här blir resultatet</h2>
          <div className="small">
            {combined!.notes.length > 0 && measurements.length > 1 && `${combined!.notes.join(" ")} `}
            {day(stats.start)} – {day(stats.end)}. Stämmer det ungefär med era fakturor? Annars är kolumnen eller enheten troligen fel.
          </div>
          <table>
            <tbody>
              <tr><td>Högsta förbrukning under en mätperiod</td><td className="n">{exact(stats.max_interval_kwh)} kWh</td></tr>
              <tr><td>Högsta medeleffekt under en mätperiod ({stats.interval_minutes} min)<div className="small">{dayTime(stats.max_interval_time)}</div></td><td className="n">{exact(stats.max_interval_kw)} kW</td></tr>
              <tr><td>Högsta timmedel<div className="small">det effektavgiften räknas på här</div></td><td className="n">{exact(stats.max_hourly_kw)} kW</td></tr>
              <tr><td>Total förbrukning i perioden</td><td className="n">{exact(stats.total_kwh / 1000)} MWh</td></tr>
              <tr><td>Medeleffekt</td><td className="n">{exact(stats.mean_kw)} kW</td></tr>
            </tbody>
          </table>
        </section>
      )}

      {combined && combined.checks.length > 0 && (
        <section className="card">
          <h2>Kontroll av datan</h2>
          <ul className="checks">
            {combined.checks.map((c) => (
              <li key={c.text} className={c.level}><span aria-label={c.level}>{ICONS[c.level]}</span>{c.text}</li>
            ))}
          </ul>
        </section>
      )}

      <fieldset className="card">
        <legend>Var ligger anläggningen?</legend>
        <div className="row">
          {LOCATIONS.map(([value, label]) => (
            <label key={value} className="check inline">
              <input type="radio" name="location" checked={location === value} onChange={() => setLocation(value)} />{label}
            </label>
          ))}
        </div>
        {found && <div className="small">Förifyllt från {found.file}: ”{found.quote}”</div>}
        <div className="small">
          Kronbeloppen räknas med en svensk effektavgift. Ligger anläggningen någon annanstans märker vi dem som ett räkneexempel.
        </div>
      </fieldset>

      <div className="stack tight">
        {data.unread > 0 && state.ai.enabled && (
          <div className="small">Ni har underlag som AI:n inte har läst. Läs det först, så slipper ni onödiga frågor.</div>
        )}
        <div className="row">
          <button className="primary" disabled={busy || !combined?.ready || !location}
            onClick={() => run(() => api.confirm(location!), "Analyserar…")}>
            Stämmer, visa analysen →
          </button>
          {!combined?.ready && <span className="small">Lös frågorna eller felen ovan först.</span>}
          {combined?.ready && !location && <span className="small">Välj var anläggningen ligger.</span>}
        </div>
        <div className="small">Ändrar ni underlaget senare tas tidigare frågor och förslag bort.</div>
      </div>
    </main>
  );
}
