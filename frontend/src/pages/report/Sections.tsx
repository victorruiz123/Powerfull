/** The analysis behind the report. All figures come from the program, the texts from the agents. */
import { CircleCheck, CircleMinus, TriangleAlert } from "lucide-react";
import type { Finding, State } from "../../api";
import { Disclosure, Notice } from "../../components/bits";
import { Chart, Heatmap } from "../../charts";
import { clock, day, dayTime, kw, month, num, sek, shortName } from "../../format";

export type Sources = Record<string, { text: string; from: string }>;

export function Evidence({ ids, sources }: { ids: string[]; sources: Sources }) {
  const known = ids.filter((id) => sources[id]);
  if (!known.length) return null;
  return (
    <Disclosure summary="What this is based on" className="evidence">
      <ul className="small">
        {known.map((id) => <li key={id}>{sources[id].text} <em>({sources[id].from})</em></li>)}
      </ul>
    </Disclosure>
  );
}

function Findings({ state, agent }: { state: State; agent: "contract" | "operation" }) {
  const plan = state.plan!;
  const found: Finding[] = plan.findings[agent] ?? [];
  if (!found.length) return null;
  const name = plan.agents.find((a) => a.id === agent)?.name;
  return (
    <section className="panel">
      <h2>Conclusions</h2>
      <div className="small">Written by the AI agent “{name}” from your material.</div>
      {found.map((f) => (
        <div key={f.title} className="divided">
          <h3>{f.title}</h3>
          <p>{f.text}</p>
          <Evidence ids={f.evidence} sources={plan.sources} />
        </div>
      ))}
    </section>
  );
}

export function Peaks({ state }: { state: State }) {
  const o = state.data!.overview!;
  const found = state.insights!;
  const share = (value: number) => (found.billed_mean_kw ? (value / found.billed_mean_kw) * 100 : 0);
  const drivers = [...found.drivers, ...(found.unmetered_kw != null ? [{ name: "Everything without its own meter", kw: found.unmetered_kw }] : [])];

  return (
    <>
      {drivers.length > 0 && (
        <section className="panel">
          <h2>What is running when the fee is set?</h2>
          <div className="small">Average of the {found.billed_hours} hours that set the fee, {kw(found.billed_mean_kw)} in total.</div>
          <table className="tbl">
            <thead><tr><th>Load</th><th className="num">Power</th><th>Share of the peak</th></tr></thead>
            <tbody>
              {drivers.map((d) => (
                <tr key={d.name}>
                  <td className="name">{d.name}</td>
                  <td className="num">{kw(d.kw)}</td>
                  <td><div className="share"><i style={{ width: `${Math.min(100, share(d.kw))}px` }} /><span>{num(share(d.kw))}%</span></div></td>
                </tr>
              ))}
            </tbody>
          </table>
          {found.ramp && (
            <p>
              On a usual weekday, consumption rises most between {clock(found.ramp.from_hour)} and {clock(found.ramp.to_hour)}:{" "}
              <strong>+{kw(found.ramp.kw)}</strong>
              {found.ramp.starts.length > 0 && <>. At the same time these go up: {found.ramp.starts.map((s) => `${s.name} (+${kw(s.kw)})`).join(", ")}</>}.
            </p>
          )}
          <p className="small">
            You are above 90% of your highest peak in only about {num(found.hours_above_90)} hours a year (above 80% in{" "}
            {num(found.hours_above_80)} hours). The fewer the hours, the easier they are to cut.
          </p>
        </section>
      )}

      <section className="panel"><Heatmap rows={found.heatmap} /></section>
      <section className="panel">
        <Chart title="A typical day" subtitle="Usual power for each hour." kind="line" xName="Hour"
          x={o.profile.weekday.map((_, h) => clock(h))}
          series={[
            { name: "Weekday", values: o.profile.weekday, color: "var(--c0)" },
            { name: "Weekend", values: o.profile.weekend, color: "var(--c1)" },
          ]} />
      </section>

      <section className="panel">
        <Disclosure summary="The five highest days">
          <table className="tbl">
            <thead><tr><th>When</th><th className="num">Power</th><th>Largest then</th></tr></thead>
            <tbody>
              {o.top_hours.slice(0, 5).map((t) => (
                <tr key={t.time}>
                  <td>{dayTime(t.time)}</td>
                  <td className="num">{kw(t.kw)}</td>
                  <td>{Object.entries(t.machines).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([n, v]) => `${shortName(n)} ${kw(v)}`).join(", ") || "no meters on single machines"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {o.interval_minutes < 60 && <p className="small">The highest single {o.interval_minutes}-minute period was {kw(o.max_interval_kw)}.</p>}
        </Disclosure>
      </section>
    </>
  );
}

export function Contract({ state }: { state: State }) {
  const found = state.subscription;
  const data = state.data!;
  const plan = state.plan!;
  const t = state.tariff;
  return (
    <>
      <section className="panel">
        <h2>How we calculate the fee</h2>
        <p>
          SEK {num(t.fee)} per kW and month on {t.basis === "top3" ? "the average of the highest hour of the three highest days" : "the month's highest hour"},{" "}
          {t.window === "all" ? "counting all hours" : "counting weekdays 06:00–22:00"}.
        </p>
        <div className="small">
          {state.tariff_source ? `From ${state.tariff_source.file}: “${state.tariff_source.quote}”`
            : state.own_fee ? "Your own figures." : "An assumption. Upload a grid invoice to use your own terms."}
        </div>
      </section>

      {found ? (
        <section className="panel">
          <h2>Subscribed power: {kw(found.kw)}</h2>
          <div className="small">From {found.file}: “{found.quote}”</div>
          <p>
            The month's highest hour has been above it in <strong>{found.months_over} of {found.months.length} months</strong>
            {found.months_over > 0 && <>, at most {kw(found.max_over_kw)} above</>}.
            {found.annual_sek ? <> Going over costs about <strong>{sek(found.annual_sek)} a year</strong>.</> : null}
          </p>
          {found.months_over_after != null && (
            <p>
              With your actions: above it in {found.months_over_after} months, highest hour {kw(found.highest_after_kw)}
              {found.annual_after_sek != null && <>, charge for going over about {sek(found.annual_after_sek)} a year</>}.
            </p>
          )}
          <Disclosure summary="Month by month">
            <table className="tbl">
              <thead><tr><th>Month</th><th className="num">Highest hour</th><th className="num">Above the ceiling</th><th className="num">With your actions</th></tr></thead>
              <tbody>
                {found.months.map((m) => (
                  <tr key={m.month}>
                    <td>{month(m.month)}</td><td className="num">{kw(m.peak_kw)}</td>
                    <td className="num">{m.over_kw > 0 ? kw(m.over_kw) : "–"}</td><td className="num">{kw(m.after_kw)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Disclosure>
          <p className="small">
            The charge for going over is not part of the saving above. The ceiling holds as your contract says: raise a change
            with the grid company only once the actions have proven to hold.
          </p>
        </section>
      ) : (
        <Notice>Your material does not say what subscribed power you have. If it is in your grid contract, upload it.</Notice>
      )}

      <Findings state={state} agent="contract" />

      {plan.selected.length > 0 && (
        <section className="panel">
          <h2>Saving month by month</h2>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead><tr><th>Month</th><th className="num">Billed today</th><th className="num">With your actions</th><th className="num">Saving</th></tr></thead>
              <tbody>
                {plan.combined.months.map((m) => (
                  <tr key={m.month}>
                    <td>{month(m.month)}{m.partial ? " (not a full month)" : ""}</td>
                    <td className="num">{kw(m.before_kw)}</td><td className="num">{kw(m.after_kw)}</td><td className="num">{sek(m.saving_sek)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="panel">
        <Disclosure summary="What is it worth to lower the peak by a certain share?" open={!plan.measures.some((m) => m.result)}>
          <table className="tbl">
            <thead><tr><th>Lower by</th><th className="num">Worth a year</th><th className="num">Hours a month above</th><th className="num">Longest stretch</th></tr></thead>
            <tbody>
              {data.levels!.map((l) => (
                <tr key={l.cut_pct}>
                  <td>{l.cut_pct}% (about {kw(l.kw_cut)})</td><td className="num">{sek(l.annual_saving_sek)}</td>
                  <td className="num">{num(l.hours_per_month)}</td><td className="num">{l.longest_run_h} h</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="small">Assumes that all use above the limit can be avoided or moved without making a new peak.</p>
        </Disclosure>
      </section>
    </>
  );
}

export function Operation({ state }: { state: State }) {
  const found = state.insights!;
  const night = found.night;
  return (
    <>
      {night && (
        <section className="panel">
          <h2>Nights (22:00–05:00) and weekends: {kw(night.kw)} on average</h2>
          <div className="small">
            About {num(Math.round(night.kwh_per_year / 100) * 100)} kWh a year, {num(night.share * 100)}% of all consumption. It
            affects what you pay for energy, but seldom the power fee.
          </div>
          {night.meters.length > 0 && (
            <table className="tbl">
              <thead><tr><th>Running then</th><th className="num">On average</th><th className="num">kWh a year</th></tr></thead>
              <tbody>
                {night.meters.map((m) => (
                  <tr key={m.name}><td className="name">{m.name}</td><td className="num">{kw(m.kw)}</td><td className="num">{num(Math.round(m.kwh_per_year / 100) * 100)}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      )}

      <section className="panel">
        <h2>If you want to cut peaks with a battery or a load limiter</h2>
        <div className="small">This is what it would have to manage to keep every month's peak lower.</div>
        <table className="tbl">
          <thead><tr><th>Lower peak</th><th className="num">Most power needed</th><th className="num">Energy on the worst day</th></tr></thead>
          <tbody>
            {found.shaving.map((s) => (
              <tr key={s.cut_pct}><td>{s.cut_pct}%</td><td className="num">{kw(s.kw)}</td><td className="num">{num(s.kwh)} kWh</td></tr>
            ))}
          </tbody>
        </table>
        <p className="small">
          Calculated on hourly values; shorter peaks may need more. Price and payback time are not included: get a quote and
          compare it with what the lower peak is worth.
        </p>
      </section>

      <Findings state={state} agent="operation" />
    </>
  );
}

export function Method({ state }: { state: State }) {
  const plan = state.plan!;
  const data = state.data!;
  const o = data.overview!;
  const found = state.insights!;
  const facts = data.facts.filter((f) => f.use).length;
  const metered = found.billed_mean_kw && found.unmetered_kw != null ? 100 - (found.unmetered_kw / found.billed_mean_kw) * 100 : null;
  return (
    <>
      <section className="panel">
        <h2>What the report rests on</h2>
        <ul>
          <li>Meter data {day(o.start)} to {day(o.end)}: {o.days} days, {o.full_months} full months, {o.interval_minutes}-minute values.</li>
          <li>
            {found.meters === 0 ? "No meters on single machines." : `${found.meters} meters on single machines`}
            {metered != null && ` that cover ${num(metered)}% of the power when the fee is set.`}
          </li>
          <li>{data.files.length} files; {facts} facts from the documents are used.{data.unread > 0 && ` ${data.unread} documents have not been read.`}</li>
          <li>The saving is calculated by billing every month again with the change in place, hour by hour. It is an estimate, not a measurement.</li>
          <li>Not included: investment costs, the price of energy, the weather, and peaks shorter than an hour.</li>
        </ul>
      </section>
      {plan.agents.length > 0 && (
        <section className="panel">
          <h2>How the report was made</h2>
          <div className="small">
            The program calculates every kW and krona. The AI agents get a summary of your material and can only point to it;
            sentences with amounts that do not match the material are removed.
          </div>
          <ul className="checks">
            {plan.agents.map((a) => {
              const Icon = !a.ran ? CircleMinus : a.ok ? CircleCheck : TriangleAlert;
              return (
                <li key={a.id} className={!a.ran ? "info" : a.ok ? "ok" : "warn"}>
                  <Icon aria-label={!a.ran ? "not needed" : a.ok ? "done" : "failed"} />
                  <div>
                    <strong>{a.name}</strong> <span className="small">{a.task}</span>
                    {a.ran && !a.ok && <div className="small">Could not run ({a.note}). Create a new report to try again.</div>}
                    {!a.ran && <div className="small">Not needed.</div>}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </>
  );
}
