import { api, type Column, type FileInfo, type Mapping, type State } from "../../api";
import type { Run } from "../../App";
import { Disclosure, Notice } from "../../components/bits";
import { Button } from "../../components/ui/button";
import { day, exact } from "../../format";

const UNIT_TEXT: Record<string, string> = {
  kWh: "kWh per period (energy)",
  MWh: "MWh per period (energy)",
  Wh: "Wh per period (energy)",
  kW: "kW (average power)",
  MW: "MW (average power)",
  W: "W (average power)",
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

  const change = (changes: Partial<Mapping>) => run(() => api.mapping(file.id, changes), "Reading the file again…");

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
    <div className="stack tight">
      <div className="field-grid">
        <label className="field">Column with total consumption
          <select value={mapping.total_column ?? ""} disabled={busy} aria-invalid={!mapping.total_column}
            onChange={(e) => change({ total_column: e.target.value })}>
            {!mapping.total_column && <option value="" disabled>Choose a column…</option>}
            {normal.map((c) => <option key={c.name}>{c.name}</option>)}
            {doubtful.length > 0 && (
              <optgroup label="Does not look like consumption">
                {doubtful.map((c) => <option key={c.name}>{c.name}</option>)}
              </optgroup>
            )}
          </select>
        </label>
        <label className="field">The numbers in that column are
          <select value={mapping.unit ?? ""} disabled={busy || !mapping.total_column} aria-invalid={!mapping.unit}
            onChange={(e) => change({ unit: e.target.value })}>
            {!mapping.unit && <option value="" disabled>Choose a unit…</option>}
            {reading.units.map((u) => <option key={u} value={u}>{UNIT_TEXT[u] ?? u}</option>)}
          </select>
        </label>
        <label className="field">Column with date and time
          <select value={mapping.time_column} disabled={busy} onChange={(e) => change({ time_column: e.target.value })}>
            {reading.time_columns.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label className="field">The time in the file marks
          <select value={mapping.label} disabled={busy} onChange={(e) => change({ label: e.target.value as Mapping["label"] })}>
            <option value="start">when the period starts</option>
            <option value="end">when the period ends</option>
          </select>
        </label>
        {mapping.date_order && (
          <label className="field">Dates are written as
            <select value={mapping.date_order} disabled={busy}
              onChange={(e) => change({ date_order: e.target.value as Mapping["date_order"] })}>
              <option value="dmy">day/month/year</option>
              <option value="mdy">month/day/year</option>
            </select>
          </label>
        )}
        {reading.sheets.length > 1 && (
          <label className="field">Sheet in the Excel file
            <select value={mapping.sheet ?? ""} disabled={busy} onChange={(e) => change({ sheet: e.target.value })}>
              {reading.sheets.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
        )}
      </div>
      <p className="small">
        Each period is {reading.interval_minutes} minutes (read from the timestamps).
        {reading.stats && ` ${day(reading.stats.start)} to ${day(reading.stats.end)}.`} {reading.label_why} {reading.notes.join(" ")}
      </p>
      {state.claude.enabled && !suggestion && (
        <div className="stack tight">
          <div>
            <Button variant="outline" size="sm" disabled={busy} onClick={() => run(() => api.interpret(file.id), "Claude is looking at the columns…")}>
              Ask Claude to read the columns
            </Button>
          </div>
          <div className="small">{state.claude.notice}</div>
        </div>
      )}
      {suggestion && (
        <Notice>
          <p>
            <strong>Claude suggests:</strong> {suggestion.total_column ?? "no column it is sure of"}
            {suggestion.unit && `, ${UNIT_TEXT[suggestion.unit] ?? suggestion.unit}`}. {suggestion.explanation}
          </p>
          {(suggestion.total_column || suggestion.unit || suggestion.label) && (
            <Button variant="outline" size="sm" disabled={busy} onClick={acceptSuggestion}>Use the suggestion</Button>
          )}
        </Notice>
      )}

      <h4>The first rows</h4>
      <div className="tbl-wrap">
        <table className="tbl">
          <thead>
            <tr><th>Time in the file</th><th>We read it as</th><th className="num">Value in the file</th><th className="num">Average power</th></tr>
          </thead>
          <tbody>
            {reading.preview.map((row, i) => (
              <tr key={i}>
                <td>{row.written}</td>
                <td>{row.start ? `${day(row.start)}, ${clockTime(row.start)}–${clockTime(row.start, row.minutes)}` : "unreadable time"}</td>
                <td className="num">{row.value ?? "–"}{row.value && mapping.unit ? ` ${mapping.unit}` : ""}</td>
                <td className="num">{row.kw == null ? "–" : `${exact(row.kw)} kW`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Disclosure summary={`All columns in the file (${reading.columns.length})`}>
        <p className="small">Tick the columns that meter one machine. They are never added to the total.</p>
        <div className="tbl-wrap">
          <table className="tbl">
            <thead><tr><th>Column</th><th>Example</th><th>Used as</th></tr></thead>
            <tbody>
              {reading.columns.map((c) => (
                <tr key={c.name} className={c.role === "excluded" || c.role === "text" ? "muted" : ""}>
                  <td className="name">{c.name}</td>
                  <td className="name">{c.sample[0] ?? ""}</td>
                  <td>
                    {c.role === "total" || c.role === "time" || c.role === "clock" ? (
                      <strong>{c.reason}</strong>
                    ) : c.selectable && mapping.total_column ? (
                      <label className="check">
                        <input type="checkbox" checked={c.role === "machine"} disabled={busy}
                          onChange={(e) => toggleMachine(c, e.target.checked)} />
                        <span>Own meter{c.role !== "machine" && <span className="small" style={{ display: "block" }}>{c.reason}</span>}</span>
                      </label>
                    ) : (
                      c.reason
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Disclosure>
    </div>
  );
}
