import { api, type Column, type FileInfo, type Mapping, type State } from "../api";
import type { Run } from "../App";
import { day, exact } from "../format";

const UNIT_TEXT: Record<string, string> = {
  kWh: "kWh per mätperiod (energi)",
  MWh: "MWh per mätperiod (energi)",
  Wh: "Wh per mätperiod (energi)",
  kW: "kW (medeleffekt)",
  MW: "MW (medeleffekt)",
  W: "W (medeleffekt)",
};

const clockTime = (iso: string, addMinutes = 0) => {
  const total = Number(iso.slice(11, 13)) * 60 + Number(iso.slice(14, 16)) + addMinutes;
  return `${String(Math.floor(total / 60) % 24).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
};

/** How one measurement file was read, with everything that can be corrected. */
export default function FileReading({ file, state, run, busy }: { file: FileInfo; state: State; run: Run; busy: boolean }) {
  const reading = file.reading!;
  const mapping = reading.mapping;
  const suggestion = reading.suggestion;

  const change = (changes: Partial<Mapping>) => run(() => api.mapping(file.id, changes), "Läser om filen…");

  const selectable = reading.columns.filter((c) => c.selectable);
  const normal = selectable.filter((c) => c.role !== "excluded");
  const doubtful = selectable.filter((c) => c.role === "excluded");

  const toggleMachine = (column: Column, on: boolean) =>
    change({ machines: on ? [...mapping.machines, column.name] : mapping.machines.filter((m) => m !== column.name) });

  const acceptSuggestion = () =>
    change({
      ...(suggestion?.total_column ? { total_column: suggestion.total_column } : {}),
      ...(suggestion?.unit ? { unit: suggestion.unit } : {}),
      ...(suggestion?.label ? { label: suggestion.label } : {}),
    });

  return (
    <>
      <div className="form columns">
        <label>Kolumn med total förbrukning
          <select value={mapping.total_column ?? ""} disabled={busy} aria-invalid={!mapping.total_column}
            onChange={(e) => change({ total_column: e.target.value })}>
            {!mapping.total_column && <option value="" disabled>Välj kolumn…</option>}
            {normal.map((c) => <option key={c.name}>{c.name}</option>)}
            {doubtful.length > 0 && (
              <optgroup label="Ser inte ut att vara förbrukning">
                {doubtful.map((c) => <option key={c.name}>{c.name}</option>)}
              </optgroup>
            )}
          </select>
        </label>
        <label>Siffrorna i kolumnen är
          <select value={mapping.unit ?? ""} disabled={busy || !mapping.total_column} aria-invalid={!mapping.unit}
            onChange={(e) => change({ unit: e.target.value })}>
            {!mapping.unit && <option value="" disabled>Välj enhet…</option>}
            {reading.units.map((u) => <option key={u} value={u}>{UNIT_TEXT[u] ?? u}</option>)}
          </select>
        </label>
        <label>Kolumn med datum och tid
          <select value={mapping.time_column} disabled={busy} onChange={(e) => change({ time_column: e.target.value })}>
            {reading.time_columns.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label>Tiden i filen anger
          <select value={mapping.label} disabled={busy} onChange={(e) => change({ label: e.target.value as Mapping["label"] })}>
            <option value="start">när mätperioden börjar</option>
            <option value="end">när mätperioden slutar</option>
          </select>
        </label>
        {mapping.date_order && (
          <label>Datum skrivs som
            <select value={mapping.date_order} disabled={busy}
              onChange={(e) => change({ date_order: e.target.value as Mapping["date_order"] })}>
              <option value="dmy">dag/månad/år</option>
              <option value="mdy">månad/dag/år</option>
            </select>
          </label>
        )}
        {reading.sheets.length > 1 && (
          <label>Blad i Excel-filen
            <select value={mapping.sheet ?? ""} disabled={busy} onChange={(e) => change({ sheet: e.target.value })}>
              {reading.sheets.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
        )}
      </div>
      <p className="small">
        Mätperiod: {reading.interval_minutes} minuter (läst ur tidsstämplarna).
        {reading.stats && ` ${day(reading.stats.start)} – ${day(reading.stats.end)}.`} {reading.label_why} {reading.notes.join(" ")}
      </p>
      {state.claude.enabled && !suggestion && (
        <div className="stack tight">
          <div><button disabled={busy} onClick={() => run(() => api.interpret(file.id), "Claude tittar på kolumnerna…")}>Be Claude tolka kolumnerna</button></div>
          <div className="small">{state.claude.notice}</div>
        </div>
      )}
      {suggestion && (
        <div className="notice">
          <strong>Claudes förslag:</strong> {suggestion.total_column ?? "ingen säker kolumn"}
          {suggestion.unit && `, ${UNIT_TEXT[suggestion.unit] ?? suggestion.unit}`}. {suggestion.explanation}
          {(suggestion.total_column || suggestion.unit || suggestion.label) && (
            <div><button disabled={busy} onClick={acceptSuggestion}>Använd förslaget</button></div>
          )}
        </div>
      )}

      <h4>De första raderna</h4>
      <table>
        <thead>
          <tr><th>Tid i filen</th><th>Vi läser det som</th><th className="n">Värde i filen</th><th className="n">Medeleffekt</th></tr>
        </thead>
        <tbody>
          {reading.preview.map((row, i) => (
            <tr key={i}>
              <td>{row.written}</td>
              <td>{row.start ? `${day(row.start)} kl. ${clockTime(row.start)}–${clockTime(row.start, row.minutes)}` : "oläslig tid"}</td>
              <td className="n">{row.value ?? "–"}{row.value && mapping.unit ? ` ${mapping.unit}` : ""}</td>
              <td className="n">{row.kw == null ? "–" : `${exact(row.kw)} kW`}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <details>
        <summary>Alla kolumner i filen ({reading.columns.length})</summary>
        <div className="small">Kryssa i de kolumner som mäter en enskild maskin. De räknas aldrig ihop med totalen.</div>
        <table>
          <thead><tr><th>Kolumn</th><th>Exempel</th><th>Används som</th></tr></thead>
          <tbody>
            {reading.columns.map((c) => (
              <tr key={c.name} className={c.role === "excluded" || c.role === "text" ? "muted" : ""}>
                <td className="name">{c.name}</td>
                <td className="name">{c.sample[0] ?? ""}</td>
                <td>
                  {c.role === "total" || c.role === "time" || c.role === "clock" ? (
                    <strong>{c.reason}</strong>
                  ) : c.selectable && mapping.total_column ? (
                    <label className="check inline">
                      <input type="checkbox" checked={c.role === "machine"} disabled={busy}
                        onChange={(e) => toggleMachine(c, e.target.checked)} />
                      <span>Egen mätare{c.role !== "machine" && <span className="small"> · {c.reason}</span>}</span>
                    </label>
                  ) : (
                    c.reason
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}
