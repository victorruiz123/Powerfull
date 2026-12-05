import { CircleCheck, CircleX, Info, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type Location, type State } from "../../api";
import type { Run } from "../../App";
import { Disclosure, Notice, Tag } from "../../components/bits";
import { Button } from "../../components/ui/button";
import { day, dayTime, exact } from "../../format";
import Facts from "./Facts";
import FileList from "./FileList";
import FileReading from "./FileReading";

const ICONS = { error: CircleX, warn: TriangleAlert, info: Info, ok: CircleCheck };
const LOCATIONS: [Location, string][] = [["se", "Sweden"], ["other", "Another country"], ["unknown", "I don't know"]];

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
    <Disclosure open={open} summary={`How we read ${file.name}`}>
      <FileReading file={file} state={state} run={run} busy={busy} />
    </Disclosure>
  );

  // reading the documents is optional, but its button is far down: say so and offer the way there
  const unread = data.unread > 0 && state.ai.enabled;
  const waiting = !combined?.ready
    ? "Answer the questions or fix the errors above first."
    : !location
      ? unread ? "Let the AI read your documents, or choose where the site is." : "Choose where the site is."
      : unread
        ? "Some documents have not been read by the AI. Reading them first saves you questions."
        : "Everything we need is here.";

  return (
    <>
      <div className="page-head">
        <h1>Check that we read your files correctly</h1>
        <p className="lead">Nothing is analysed until you approve. Correct anything that looks wrong.</p>
        {data.source === "sample" && <div><Tag kind="measured">Real sample data from a factory in Ireland, not your company</Tag></div>}
        {data.source === "sandbox" && <div><Tag kind="invented">Invented example company. Nothing here is about a real business.</Tag></div>}
      </div>

      {state.problems.map((p) => <Notice tone="warn" key={p}>{p}</Notice>)}

      {combined && combined.questions.length > 0 && (
        <Notice tone="warn" role="status">
          <strong>We need your help:</strong>
          <ul>{combined.questions.map((q) => <li key={q}>{q}</li>)}</ul>
        </Notice>
      )}
      {!measurements.length && (
        <Notice tone="warn" role="status">
          <strong>Meter data is missing.</strong> Upload your consumption hour by hour (or every 15 minutes). You can usually
          download it from your grid company's customer portal.
        </Notice>
      )}

      <FileList state={state} run={run} busy={busy} />
      <Facts state={state} run={run} busy={busy} />

      {needsHelp.map((file) => (
        <section className="panel" key={file.id}>{readingOf(file, true)}</section>
      ))}
      {settled.length > 0 && (
        <section className="panel">
          <Disclosure summary={`How we read the ${settled.length === 1 ? "other meter file" : `${settled.length} meter files`}`}>
            <div className="stack">{settled.map((file) => <div key={file.id} className="divided">{readingOf(file, false)}</div>)}</div>
          </Disclosure>
        </section>
      )}

      <div className="two-col">
        {stats && (
          <section className="panel">
            <h2>What the figures come to</h2>
            <div className="small">
              {combined!.notes.length > 0 && measurements.length > 1 && `${combined!.notes.join(" ")} `}
              {day(stats.start)} to {day(stats.end)}. Do these roughly match your invoices? If not, the column or unit is probably wrong.
            </div>
            <table className="tbl">
              <tbody>
                <tr><td>Most energy in one period</td><td className="num">{exact(stats.max_interval_kwh)} kWh</td></tr>
                <tr><td>Highest average power in one period ({stats.interval_minutes} min)<div className="small">{dayTime(stats.max_interval_time)}</div></td><td className="num">{exact(stats.max_interval_kw)} kW</td></tr>
                <tr><td>Highest hour<div className="small">what the power fee is based on here</div></td><td className="num">{exact(stats.max_hourly_kw)} kW</td></tr>
                <tr><td>All electricity in the period</td><td className="num">{exact(stats.total_kwh / 1000)} MWh</td></tr>
                <tr><td>Average power</td><td className="num">{exact(stats.mean_kw)} kW</td></tr>
              </tbody>
            </table>
          </section>
        )}
        <div className="stack">
          {combined && combined.checks.length > 0 && (
            <section className="panel">
              <h2>Data checks</h2>
              <ul className="checks">
                {combined.checks.map((c) => {
                  const Icon = ICONS[c.level];
                  return <li key={c.text} className={c.level}><Icon aria-label={c.level} />{c.text}</li>;
                })}
              </ul>
            </section>
          )}
          <fieldset className="panel" style={{ border: 0, margin: 0 }}>
            <legend className="sr-only">Where is the site?</legend>
            <h2 aria-hidden="true">Where is the site?</h2>
            <div className="row">
              {LOCATIONS.map(([value, label]) => (
                <label key={value} className="check">
                  <input type="radio" name="location" checked={location === value} onChange={() => setLocation(value)} />{label}
                </label>
              ))}
            </div>
            {found && <div className="small">Filled in from {found.file}: “{found.quote}”</div>}
            <div className="small">
              Amounts in SEK use a Swedish power fee. If the site is somewhere else they are labelled as a hypothetical example.
            </div>
          </fieldset>
        </div>
      </div>

      <div className="actionbar">
        <p>
          {waiting}{" "}
          {unread && (
            <Button variant="link" size="inline"
              onClick={() => document.getElementById("read-documents")?.scrollIntoView({ behavior: "smooth", block: "center" })}>
              Show me
            </Button>
          )}
          <span className="small" style={{ display: "block", fontWeight: 500 }}>If you change the files later, earlier questions and reports are removed.</span>
        </p>
        <Button size="lg" disabled={busy || !combined?.ready || !location}
          onClick={() => run(() => api.confirm(location!), "Analysing…").then((s) => s && window.scrollTo({ top: 0 }))}>
          Looks right, show my analysis
        </Button>
      </div>
    </>
  );
}
