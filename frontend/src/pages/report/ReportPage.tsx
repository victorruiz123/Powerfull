import { Printer, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { api, type State } from "../../api";
import type { Run } from "../../App";
import { Disclosure, Notice, Tag } from "../../components/bits";
import { Button } from "../../components/ui/button";
import { Chart } from "../../charts";
import { clock, day, dayTime, kw, longDay, num, sek } from "../../format";
import Assumptions from "../Assumptions";
import Missing from "../Missing";
import LocalGridPanel from "./LocalGridPanel";
import Measures from "./Measures";
import { Contract, Method, Operation, Peaks } from "./Sections";
import Usage from "./Usage";

const TABS = [
  ["peaks", "Peaks", Peaks],
  ["contract", "Contract and fee", Contract],
  ["operation", "Nights and control", Operation],
  ["method", "How we did it", Method],
] as const;

/** Everything folded away is opened first, so that the printed report is complete. */
function print() {
  document.querySelectorAll("details").forEach((d) => (d.open = true));
  window.print();
}

/** The answer first: what it is worth, why, and the three figures behind it. */
function Verdict({ state }: { state: State }) {
  const plan = state.plan!;
  const o = state.data!.overview!;
  const combined = plan.combined;
  const chosen = plan.measures.filter((m) => m.result && plan.selected.includes(m.id));
  const calculated = plan.measures.some((m) => m.result);
  const assumed = chosen.some((m) => m.kw_source !== "data");
  const saves = chosen.length > 0 && combined.annual_saving_sek >= 500;
  // Going over the subscribed power is a charge of its own, so it is never added into the saving.
  const ceiling = state.subscription;
  const overrun = chosen.length && ceiling?.annual_sek != null && ceiling.annual_after_sek != null
    ? ceiling.annual_sek - ceiling.annual_after_sek : 0;
  // With no measure to count, show what a lower peak is worth: that follows from the main meter alone.
  const target = chosen.length ? null : state.data!.levels!.find((l) => l.cut_pct === 10);
  const example = state.assumptions.length > 0;

  const headline = saves
    ? `You could save ${assumed ? "up to about" : "about"} ${sek(combined.annual_saving_sek)} a year.`
    : !calculated
      ? "We need one more figure before we can calculate a saving."
      : chosen.length
        ? "The ticked actions do not lower your power fee noticeably."
        : "Tick actions below to see what they are worth together.";

  const figures = [
    {
      label: "Highest peak",
      value: kw(o.peak_kw),
      text: dayTime(o.peak_time),
    },
    {
      label: example ? "Power fee a year, example" : "Power fee a year",
      value: sek(o.annual_fee_sek),
      text: `At SEK ${num(state.tariff.fee)} per kW and month`,
    },
    target
      ? {
          label: "A 10% lower peak is worth",
          value: sek(target.annual_saving_sek),
          text: "A year. A target, not a calculated action.",
          good: true,
        }
      : {
          label: "Monthly peak lowered by",
          value: kw(combined.avg_peak_cut_kw),
          text: "On average, with the ticked actions",
          good: combined.avg_peak_cut_kw >= 1,
        },
  ];

  return (
    <section className="verdict">
      <div className="verdict-head">
        <h2 aria-live="polite" className={saves ? "is-good" : ""}>
          {!calculated && <TriangleAlert aria-hidden="true" />}
          {headline}
        </h2>
        {saves && (
          <p className="small">
            On your power fee, with {chosen.length === 1 ? "one action" : `${chosen.length} actions`} calculated together on
            your meter data. An estimate, not a guarantee.
            {assumed && " Some power figures are given rather than measured, so the real saving is probably lower."}
            {overrun >= 500 && ` About ${sek(overrun)} less in charges for going over your subscribed power comes on top.`}
          </p>
        )}
        {!calculated && <p className="small">See below what to add. Until then you can see what a lower peak would be worth.</p>}
        {plan.summary && <p className="verdict-summary">{plan.summary}</p>}
      </div>
      <dl className="verdict-figures">
        {figures.map((f) => (
          <div key={f.label} className={"good" in f && f.good ? "is-good" : ""}>
            <dt>{f.label}</dt>
            <dd className="verdict-value">{f.value}</dd>
            <dd className="small">{f.text}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default function ReportPage({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const [feedback, setFeedback] = useState("");
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("peaks");
  const plan = state.plan!;
  const data = state.data!;
  const o = data.overview!;
  const combined = plan.combined;
  const chosen = plan.measures.filter((m) => m.result && plan.selected.includes(m.id));
  const calculated = plan.measures.some((m) => m.result);

  const recalculate = async () => {
    if (await run(() => api.plan(state.answers, feedback), "The AI agents are writing a new report…")) {
      setFeedback("");
      window.scrollTo({ top: 0 });
    }
  };

  return (
    <>
      <div className="head-row">
        <div>
          <h1>Your electricity report</h1>
          <p className="small">
            Meter data from {day(o.start)} to {day(o.end)}, {data.files.length} {data.files.length === 1 ? "file" : "files"}.{" "}
            {data.source === "sample" && <Tag kind="plain">Sample data, not your company</Tag>}
            {data.source === "sandbox" && <Tag kind="invented">Invented example company</Tag>}
          </p>
        </div>
        <Button variant="outline" className="no-print" onClick={print}><Printer /> Save as PDF</Button>
      </div>

      {data.source === "sample" && <Notice tone="warn">This is built on sample data, not on your company.</Notice>}
      {plan.note && <Notice tone="warn">{plan.note}</Notice>}

      <Verdict state={state} />
      <Assumptions state={state} />
      {!calculated && <Missing state={state} run={run} busy={busy} alsoAsked={plan.open_questions} />}

      <Usage state={state} />

      <Measures state={state} run={run} busy={busy} />

      {chosen.length > 0 && (
        <section className="panel">
          <Chart title="Your highest day, before and after"
            subtitle={`${longDay(combined.peak_day.date)}: how it would have looked with the ticked actions.`}
            kind="line" xName="Hour" height={260} x={combined.peak_day.before.map((_, h) => clock(h))}
            series={[
              { name: "As it was", values: combined.peak_day.before, color: "var(--s-today)" },
              { name: "With your actions", values: combined.peak_day.after, color: "var(--s-after)" },
            ]} />
        </section>
      )}

      <LocalGridPanel state={state} />

      {(plan.followup.length > 0 || chosen.length > 0) && (
        <section className="panel">
          <h2>How to follow up</h2>
          {chosen.length > 0 && (
            <p className="warning-line">
              <strong>One missed day shows on the bill.</strong> If the actions are skipped on the one day each month when you
              use the most,{" "}
              {combined.annual_saving_missed_sek < 500
                ? `almost nothing of the ${sek(combined.annual_saving_sek)} a year is left`
                : `the saving is about ${sek(combined.annual_saving_missed_sek)} a year instead of ${sek(combined.annual_saving_sek)}`}
              . So make changes to settings and schedules that happen by themselves.
            </p>
          )}
          <ul>{plan.followup.map((s) => <li key={s}>{s}</li>)}</ul>
        </section>
      )}

      {state.insights && (
        <section className="panel">
          <Disclosure summary="All the details" hint="peaks, contract, nights and how the report was made">
            <div className="tabs" role="tablist" aria-label="Details">
              {TABS.map(([key, label]) => (
                <button key={key} type="button" role="tab" id={`tab-${key}`} className="tab" aria-selected={tab === key}
                  aria-controls={`panel-${key}`} onClick={() => setTab(key)}>
                  {label}
                </button>
              ))}
            </div>
            {/* all are rendered, so that the printed report has every section */}
            {TABS.map(([key, label, Section]) => (
              <div key={key} role="tabpanel" id={`panel-${key}`} aria-labelledby={`tab-${key}`}
                className={`tab-panel details ${tab === key ? "" : "off"}`}>
                <h2 className="print-only">{label}</h2>
                <Section state={state} />
              </div>
            ))}
          </Disclosure>
        </section>
      )}

      {calculated && <Missing state={state} run={run} busy={busy} alsoAsked={plan.open_questions} />}

      {state.ai.enabled && (
        <section className="panel no-print">
          <Disclosure summary="Something wrong or missing?" hint="Tell the agents and get a new report">
            <div className="stack tight">
              <textarea rows={3} maxLength={2000} value={feedback} onChange={(e) => setFeedback(e.target.value)}
                aria-label="Your comment on the report"
                placeholder="For example: The oven cannot be moved, but the forklift charging (40 kW) can run at night." />
              <div><Button disabled={busy} onClick={recalculate}>Create a new report</Button></div>
            </div>
          </Disclosure>
        </section>
      )}

      <p className="small">
        The amounts are estimates from your meter data and the power fee you gave, not guaranteed savings. Moving consumption
        lowers the power fee but not the number of kilowatt-hours. Powerfull controls no equipment. Check safety and
        production requirements before you change anything.
      </p>
    </>
  );
}
