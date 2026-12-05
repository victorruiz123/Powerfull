/** The analysis of the confirmed meter data: the most important finding first, details below. */
import { useState } from "react";
import { api, type State } from "../../api";
import type { Run } from "../../App";
import { Disclosure, Notice, Segmented } from "../../components/bits";
import { Button } from "../../components/ui/button";
import { Chart, DayBars } from "../../charts";
import { clock, day, dayTime, energy, kw, longDay, longMonth, month, num, sek, shortName } from "../../format";
import { go } from "../../router";
import Assumptions from "../Assumptions";
import Dropzone from "./Dropzone";

const CUTS: [number, string][] = [[0, "Today"], [5, "−5%"], [10, "−10%"], [15, "−15%"], [20, "−20%"]];

function sourceName(state: State): string {
  const data = state.data!;
  if (data.source === "sample") return "Sample data from a factory in Ireland, not your company";
  if (data.source === "sandbox") return "Invented example company (VoltEdge Components), not real information";
  return data.files.length === 1 ? data.files[0].name : `${data.files.length} files`;
}

/** The highest hour of every day in one month, held against a lower limit. */
function CeilingPanel({ state }: { state: State }) {
  const o = state.data!.overview!;
  const levels = state.data!.levels!;
  const highest = o.months.reduce((a, b) => (b.billed_kw > a.billed_kw ? b : a));
  const [chosen, setChosen] = useState(highest.month);
  const [cut, setCut] = useState(10);
  const row = o.months.find((m) => m.month === chosen) ?? highest;
  const level = levels.find((l) => l.cut_pct === cut);
  const top3 = state.tariff.basis === "top3";

  return (
    <section className="panel">
      <div className="split-chart">
        <DayBars
          title="Highest hour of each day"
          subtitle={top3 ? "Your fee follows the average of the three highest days in the month." : "Your fee follows the tallest bar of the month."}
          days={o.daily}
          month={row.month}
          // the same limit the program uses for these levels: that much below the month's billed power
          cap={row.billed_kw * (1 - cut / 100)}
          capName={cut === 0 ? "Billed power" : `Limit ${cut}% lower`}
          controls={
            <select aria-label="Month" value={row.month} onChange={(e) => setChosen(e.target.value)} style={{ width: "auto" }}>
              {o.months.map((m) => (
                <option key={m.month} value={m.month}>{longMonth(m.month)}{m.partial ? " (part)" : ""}</option>
              ))}
            </select>
          }
        />
        <aside>
          <div className="stack tight">
            <h3>What if your peaks were lower?</h3>
            <Segmented label="Limit" options={CUTS} value={cut} onChange={setCut} />
          </div>
          {level ? (
            <div aria-live="polite" className="stack tight">
              <div>
                <div className="figure good">{sek(level.annual_saving_sek)}</div>
                <div className="strong">a year, if every month's peak is {cut}% lower</div>
              </div>
              <p>
                About {num(level.hours_per_month)} hours a month are above that limit, at most {level.longest_run_h}{" "}
                {level.longest_run_h === 1 ? "hour" : "hours"} in a row.
              </p>
              <p className="small">
                A target, not yet a plan. It assumes that all use above the line can be avoided or moved without making a new peak.
              </p>
            </div>
          ) : (
            <div aria-live="polite" className="stack tight">
              <div>
                <div className="figure">{kw(row.billed_kw)}</div>
                <div className="strong">is billed for {longMonth(row.month)}</div>
              </div>
              <p>That is {sek(row.fee_sek)} in power fee for the month.</p>
              <p className="small">Choose a lower limit to see what it would be worth.</p>
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}

export default function Overview({ state, run, busy, onNext }: { state: State; run: Run; busy: boolean; onNext: () => void }) {
  const data = state.data!;
  const o = data.overview!;
  const combined = data.combined!;
  const used = data.facts.filter((f) => f.use).length;
  const top = o.top_hours[0];

  return (
    <>
      <div className="page-head">
        <h1>Your highest hour was {kw(o.peak_kw)}, on {longDay(o.peak_time)} at {o.peak_time.slice(11, 16)}.</h1>
        <p className="lead">
          {sourceName(state)}. Meter data from {day(o.start)} to {day(o.end)}, {o.days} days.
        </p>
        <p className="small">
          The billed total is “{combined.total_column}”, in {o.interval_minutes}-minute values.
          {used > 0 && ` ${used} facts from your documents are used.`}{" "}
          <Button variant="link" size="inline" disabled={busy} onClick={() => run(api.unconfirm, "Opening…")}>Change data</Button>
        </p>
      </div>

      {state.problems.map((p) => <Notice tone="warn" key={p}>{p}</Notice>)}
      {combined.checks.filter((c) => c.level === "warn").map((c) => <Notice tone="warn" key={c.text}>{c.text}</Notice>)}
      {o.full_months < 12 && (
        <Notice>
          The data covers {o.full_months} full months. Yearly figures are scaled up from them and do not account for the seasons.
        </Notice>
      )}
      <Assumptions state={state} />

      <div className="kpis">
        <div className="kpi">
          <div className="kpi-label">Highest hour</div>
          <div className="kpi-value">{kw(o.peak_kw)}</div>
          <div className="small">
            {dayTime(o.peak_time)}
            {o.interval_minutes < 60 && `. Highest ${o.interval_minutes}-minute period ${kw(o.max_interval_kw)}`}
          </div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Power fee per year, {state.assumptions.length ? "example" : "about"}</div>
          <div className="kpi-value">{sek(o.annual_fee_sek)}</div>
          <div className="small">at SEK {state.tariff.fee} per kW and month. You can change this in the next step.</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Electricity used in the period</div>
          <div className="kpi-value">{energy(o.total_kwh)}</div>
          <div className="small">Never much below {kw(o.base_kw)}, even when it is quiet</div>
        </div>
      </div>

      <CeilingPanel state={state} />

      <section className="panel">
        <Disclosure summary="More about your consumption">
          <div className="stack">
            <Chart title="Highest hour each month" kind="column" xName="Month" x={o.months.map((m) => month(m.month))}
              series={[{ name: "Highest hour", values: o.months.map((m) => m.peak_kw), color: "var(--s-today)" }]} />
            <div className="divided">
              <Chart title="A typical day" subtitle="Usual power for each hour." kind="line" xName="Hour"
                x={o.profile.weekday.map((_, h) => clock(h))}
                series={[
                  { name: "Weekday", values: o.profile.weekday, color: "var(--c0)" },
                  { name: "Weekend", values: o.profile.weekend, color: "var(--c1)" },
                ]} />
            </div>
            {Object.keys(top.machines).length > 0 && (
              <div className="divided">
                <h2>What was running at the highest hour?</h2>
                <div className="small">{dayTime(top.time)}, {kw(top.kw)} in total</div>
                <table className="tbl">
                  <tbody>
                    {Object.entries(top.machines).sort((a, b) => b[1] - a[1]).map(([name, value]) => (
                      <tr key={name}><td>{shortName(name)}</td><td className="num">{kw(value)}</td></tr>
                    ))}
                    {top.unmetered_kw != null && <tr><td>Everything without its own meter</td><td className="num">{kw(top.unmetered_kw)}</td></tr>}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </Disclosure>
      </section>

      <Dropzone run={run} busy={busy} compact />
      <p className="small">{state.ai.enabled ? state.ai.notice : "No AI key is set: you get standard questions and a purely numerical analysis."}</p>

      <div className="actionbar pinned">
        <p>{state.plan ? "Your report is ready." : "Next, tell us what the files cannot show."}</p>
        <div className="row">
          {state.plan && <Button variant="outline" size="lg" disabled={busy} onClick={onNext}>Review the questions</Button>}
          <Button size="lg" disabled={busy} onClick={state.plan ? () => go("report") : onNext}>
            {state.plan ? "Open your report" : "Next: answer a few questions"}
          </Button>
        </div>
      </div>
    </>
  );
}
