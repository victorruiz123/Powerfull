/** How the company uses electricity, in one chart and a few plain facts. */
import type { State } from "../../api";
import { Chart } from "../../charts";
import { clock, kw, month, num, shortName } from "../../format";
import { Evidence } from "./Sections";

export default function Usage({ state }: { state: State }) {
  const o = state.data!.overview!;
  const found = state.insights;
  const plan = state.plan!;
  const months = o.months.map((m) => month(m.month));
  const withMeasures = plan.selected.length > 0 && plan.combined.months.length > 0;
  const after = new Map(plan.combined.months.map((m) => [m.month, m.after_kw]));
  const usual = o.profile.weekday.map((v) => v ?? 0);
  const busiest = usual.indexOf(Math.max(...usual));
  const drivers = found?.drivers.slice(0, 3) ?? [];

  const facts: { label: string; value: string; text: string }[] = [
    { label: "Busiest time of day", value: clock(busiest), text: `An ordinary weekday reaches ${kw(usual[busiest])} then.` },
  ];
  if (drivers.length) {
    facts.push({
      label: "Largest load when the fee is set",
      value: shortName(drivers[0].name),
      text: drivers.map((d) => `${shortName(d.name)} ${kw(d.kw)}`).join(", "),
    });
  }
  facts.push(
    found?.night
      ? { label: "Nights and weekends", value: kw(found.night.kw), text: "Average use when little should be running." }
      : { label: "Quietest level", value: kw(o.base_kw), text: "Use never gets much lower than this." },
  );
  if (found) {
    facts.push({
      label: "How often you are near your peak",
      value: `${num(found.hours_above_90)} hours a year`,
      text: "Above 90% of your highest hour. The fewer there are, the easier to cut.",
    });
  }
  const conclusions = plan.findings.peaks ?? [];

  return (
    <section>
      <h2 className="section-title">How you use electricity</h2>
      <div className="panel usage">
        <div className="usage-chart">
          <Chart title="Billed power each month" subtitle="The power fee is calculated on these peaks."
            kind={withMeasures ? "line" : "column"} xName="Month" x={months} height={260}
            series={withMeasures
              ? [
                  { name: "Today", values: o.months.map((m) => m.billed_kw), color: "var(--s-today)" },
                  { name: "With your actions", values: o.months.map((m) => after.get(m.month) ?? null), color: "var(--s-after)" },
                ]
              : [{ name: "Billed power", values: o.months.map((m) => m.billed_kw), color: "var(--s-today)" }]} />
        </div>
        <dl className="facts">
          {facts.map((f) => (
            <div key={f.label}>
              <dt>{f.label}</dt>
              <dd className="fact-value">{f.value}</dd>
              <dd className="small">{f.text}</dd>
            </div>
          ))}
        </dl>
      </div>
      {conclusions.length > 0 && (
        <div className="panel conclusions">
          <h3>Why your peaks happen</h3>
          {conclusions.map((f) => (
            <div key={f.title} className="divided">
              <p><strong>{f.title}.</strong> {f.text}</p>
              <Evidence ids={f.evidence} sources={plan.sources} />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
