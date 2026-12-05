/** The report's proposals: what to do, in which order, and what each step is expected to give. */
import { Check, ChevronDown, Lightbulb, Waypoints } from "lucide-react";
import { useState } from "react";
import { api, type Measure, type State } from "../../api";
import type { Run } from "../../App";
import { Disclosure } from "../../components/bits";
import { Button } from "../../components/ui/button";
import { clock, energy, kw, num, parseNumber, sek, shortName } from "../../format";
import { Evidence, type Sources } from "./Sections";

// a window that ends at midnight is written 24:00, so it does not look like it ends before it starts
export const hours = ([from, to]: [number, number]) => `${clock(from)}–${to === 24 ? "24:00" : clock(to)}`;

const EFFORT = { low: "Small effort", medium: "Medium effort", high: "Large effort" };
const GROUPS = [
  ["now", "Do now", "Routines and settings"],
  ["plan", "Plan", "Needs control equipment or planning"],
  ["investigate", "Look into first", "Needs study, measurement or investment"],
] as const;

/** Say in words exactly what was calculated, so it can be checked against reality. */
function basis(m: Measure, sources: Sources): string {
  const fact = m.evidence.find((id) => id.startsWith("F"));
  const origin = m.kw_source === "document" && fact && sources[fact] ? `according to ${sources[fact].from}` : "your figure";
  const load = m.column ? `The metered consumption of ${shortName(m.column)}` : `${num(m.kw)} kW (${origin})`;
  const when = `${hours(m.block!)} ${m.days === "weekdays" ? "on weekdays" : "every day"}`;
  const what = m.type === "shift" ? `is moved from ${when} to ${hours(m.move!)}` : `is removed ${when}`;
  const assumption = m.column ? "" : " This assumes that it runs the whole of that time today.";
  const kept = m.keep_kw ? ` ${kw(m.keep_kw)} may keep running; only what is above that changes.` : "";
  return `${load} ${what}.${kept}${assumption}`;
}

/** "Move from 07:00–09:00 to 20:00–22:00, weekdays" */
function when(m: Measure): string | null {
  if (!m.block) return null;
  const days = m.days === "weekdays" ? "weekdays" : "every day";
  // a measure waiting for its power is marked as advice until then; "planned" says what it will be
  const kind = m.planned ?? m.type;
  if (kind === "shift" && m.move) return `Move from ${hours(m.block)} to ${hours(m.move)}, ${days}`;
  return `${kind === "reduce" ? "Less use" : "Concerns"} ${hours(m.block)}, ${days}`;
}

/** The expected effect, in a few words. A given power counts as running the whole window, so it is a ceiling. */
function Value({ m }: { m: Measure }) {
  if (!m.result) {
    return (
      <div className="measure-value">
        <span>Not calculated</span>
        <span className="small">{m.planned ? "Add its power below" : "Advice"}</span>
      </div>
    );
  }
  const saving = m.result.annual_saving_sek;
  if (saving >= 500) {
    return (
      <div className="measure-value good">
        <span>{m.kw_source === "data" ? "About" : "Up to about"} {sek(saving)}</span>
        <span className="small">a year, {kw(m.result.avg_peak_cut_kw)} lower peak</span>
      </div>
    );
  }
  if (saving <= -500) {
    return (
      <div className="measure-value bad">
        <span>Do not do this</span>
        <span className="small">{sek(-saving)} more a year</span>
      </div>
    );
  }
  return (
    <div className="measure-value">
      <span>No real gain</span>
      <span className="small">on its own</span>
    </div>
  );
}

/** What the action means for the others on the local grid, at the hour when it is busiest. */
function GridEffect({ m, state }: { m: Measure; state: State }) {
  const grid = state.local_grid;
  const relief = grid?.relief[m.id];
  if (!grid || relief == null || Math.abs(relief) < 1) return null;
  return (
    <div className={`grid-effect ${relief > 0 ? "helps" : "adds"}`}>
      <Waypoints aria-hidden="true" />
      {relief > 0
        ? `Also takes ${kw(relief)} off the local grid at ${clock(grid.busiest_hour)}, its busiest hour`
        : `Adds ${kw(-relief)} to the local grid at ${clock(grid.busiest_hour)}, its busiest hour`}
    </div>
  );
}

/** The one figure a measure is missing. The program calculates as soon as it is filled in. */
function Power({ measure, run, busy }: { measure: Measure; run: Run; busy: boolean }) {
  const [value, setValue] = useState(measure.kw ? String(measure.kw) : "");
  const typed = parseNumber(value);
  return (
    <form className="power" onSubmit={(e) => {
      e.preventDefault();
      if (typed > 0) run(() => api.measurePower(measure.id, typed), "Calculating…");
    }}>
      <label className="field">Power in kW{measure.equipment ? ` of ${measure.equipment}` : ""}
        <input type="text" inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} />
      </label>
      <Button type="submit" variant="outline" disabled={busy || !(typed > 0)}>{measure.result ? "Recalculate" : "Calculate"}</Button>
      <div className="small">
        We calculate as if it runs the whole of {hours(measure.block!)}. If it only runs now and then, the saving is much
        smaller. Meter readings for the machine give a surer answer.
      </div>
    </form>
  );
}

function Row({ m, state, run, busy }: { m: Measure; state: State; run: Run; busy: boolean }) {
  const plan = state.plan!;
  const [open, setOpen] = useState(false);
  const selected = !!m.result && plan.selected.includes(m.id);
  const toggle = () =>
    run(() => api.select(selected ? plan.selected.filter((s) => s !== m.id) : [...plan.selected, m.id]), "Recalculating…");
  const body = `body-${m.id}`;
  const timing = when(m);

  return (
    <li className={`measure ${selected ? "is-selected" : ""}`} id={m.id}>
      <div className="measure-top">
        {m.result ? (
          <button type="button" className="tick" role="checkbox" aria-checked={selected} disabled={busy}
            aria-label={`Count “${m.title}” in the total`} title="Count in the total" onClick={toggle}>
            {selected && <Check />}
          </button>
        ) : (
          <span className="tick none" aria-hidden="true"><Lightbulb /></span>
        )}
        <div className="measure-title">
          <strong>{m.title}</strong>
          <div className="small">
            {[timing, m.effort && EFFORT[m.effort]].filter(Boolean).join(". ")}
          </div>
          <GridEffect m={m} state={state} />
        </div>
        <Value m={m} />
        <button type="button" className="measure-toggle" aria-expanded={open} aria-controls={body}
          aria-label={`${open ? "Hide" : "Show"} details for “${m.title}”`} onClick={() => setOpen(!open)}>
          <ChevronDown />
        </button>
      </div>

      {m.planned && !m.result && <div className="measure-extra"><Power measure={m} run={run} busy={busy} /></div>}

      <div className={`measure-body ${open ? "" : "off"}`} id={body}>
        {m.result && m.result.annual_saving_sek >= 500 && (
          <p>
            <strong>Expected effect:</strong> the billed peak is on average {kw(m.result.avg_peak_cut_kw)} lower each month
            {m.result.kwh_moved_per_year > 0 && `, and ${energy(m.result.kwh_moved_per_year)} a year is moved`}
            {m.result.kwh_removed_per_year > 0 && `, and ${energy(m.result.kwh_removed_per_year)} a year is no longer used`}.
          </p>
        )}
        <p>{m.why}</p>
        {m.how.length > 0 && (<><h4>How to do it</h4><ul>{m.how.map((s) => <li key={s}>{s}</li>)}</ul></>)}
        {m.check_first.length > 0 && (<><h4>Check first</h4><ul>{m.check_first.map((s) => <li key={s}>{s}</li>)}</ul></>)}
        {m.review?.verdict === "check" && m.review.reason && <p className="warning-line">Safety reviewer: {m.review.reason}</p>}
        {m.review?.verdict === "ok" && <p className="small">Checked against your requirements: nothing in the material stands in the way.</p>}
        {m.result ? (
          <>
            {m.result.annual_saving_sek <= -500 && (
              <p>According to your meter data this change would create a new, higher peak. It is therefore not counted.</p>
            )}
            <p className="small">How it was calculated: {basis(m, plan.sources)}</p>
            {m.result.fit_share < 0.95 && (
              <p className="small">
                Only {num(m.result.fit_share * 100)}% fits into the new hours, because the load cannot draw more than it does
                at most. The rest is counted as staying where it is.
              </p>
            )}
          </>
        ) : (
          <p className="small">{m.not_calculated ?? "This one cannot be calculated from hourly values."}</p>
        )}
        {m.planned && m.result && <Power key={`${m.id}-${m.kw}`} measure={m} run={run} busy={busy} />}
        <Evidence ids={m.evidence} sources={plan.sources} />
      </div>
    </li>
  );
}

/** Measures that save money first, then advice, then what the calculation argues against. */
const rank = (m: Measure) => {
  const saving = m.result?.annual_saving_sek;
  if (saving == null) return 0;
  return saving >= 500 ? saving : saving <= -500 ? -2 : -1;
};

export default function Measures({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const plan = state.plan!;
  const kept = plan.measures.filter((m) => !m.rejected);
  const rejected = plan.measures.filter((m) => m.rejected);
  const byId = new Map(kept.map((m) => [m.id, m]));
  const against = (m: Measure) => (m.result?.annual_saving_sek ?? 0) <= -500;

  // what the calculation argues against is never listed as something to do
  const groups: { title: string; hint: string; items: Measure[] }[] = GROUPS.map(([key, title, hint]) => ({
    title, hint,
    items: plan.actions[key].map((id) => byId.get(id)!).filter((m) => m && !against(m)),
  }));
  const placed = new Set(groups.flatMap((g) => g.items.map((m) => m.id)));
  groups.push({ title: "Other ideas", hint: "", items: kept.filter((m) => !placed.has(m.id) && !against(m)) });
  groups.push({ title: "Not recommended", hint: "The calculation argues against these", items: kept.filter(against) });
  const shown = groups.filter((g) => g.items.length);

  if (!kept.length && !rejected.length) {
    return (
      <section className="panel">
        <h2>What to do</h2>
        <p>No action could be proposed from this material. Add what is listed below, or describe your equipment in the box at the bottom.</p>
      </section>
    );
  }

  return (
    <section>
      <h2 className="section-title">What to do</h2>
      <p className="small">
        Tick what you would do. The total is calculated with all ticked actions together, so single effects cannot simply be
        added up.
      </p>
      {shown.map((g) => (
        <div key={g.title}>
          <div className="group-head">
            <h3>{g.title}</h3>
            <span className="small">{g.hint}</span>
          </div>
          <ul className="measures">
            {[...g.items].sort((a, b) => rank(b) - rank(a)).map((m) => <Row key={m.id} m={m} state={state} run={run} busy={busy} />)}
          </ul>
        </div>
      ))}
      {rejected.length > 0 && (
        <div className="panel" style={{ marginTop: 18 }}>
          <Disclosure summary={`Taken out by the safety review (${rejected.length})`}>
            <ul>
              {rejected.map((m) => (
                <li key={m.id}>
                  <strong>{m.title}</strong>
                  <div>{m.review?.reason}</div>
                  <Evidence ids={m.evidence} sources={plan.sources} />
                </li>
              ))}
            </ul>
          </Disclosure>
        </div>
      )}
    </section>
  );
}
