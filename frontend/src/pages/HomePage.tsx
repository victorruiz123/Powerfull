import { Upload } from "lucide-react";
import { useState } from "react";
import type { State } from "../api";
import { Tag } from "../components/bits";
import { Button } from "../components/ui/button";
import { PATHS } from "../router";

/** A made-up day, only to show the idea. It carries no units and no figures about anyone. */
const DAY = [22, 20, 20, 21, 25, 36, 58, 96, 91, 76, 70, 63, 50, 67, 74, 65, 54, 40, 34, 30, 28, 26, 24, 22];

function CeilingDemo() {
  const highest = Math.max(...DAY);
  const [limit, setLimit] = useState(74);
  const above = DAY.filter((v) => v > limit).length;
  return (
    <div className="panel">
      <div className="panel-head">
        <h2>Lower the line, lower the fee</h2>
        <Tag kind="plain">Illustration, not real data</Tag>
      </div>
      <div className="ceiling is-demo" style={{ marginTop: 36 }}>
        <div className="ceiling-plot" role="img"
          aria-label={`An illustrated day, hour by hour. ${above} hours are above the line.`}>
          {DAY.map((v, hour) => (
            <div key={hour} className="ceiling-day" style={{ animationDelay: `${hour * 18}ms` }}>
              {v > limit && <i className="over" style={{ height: `${v - limit}%` }} />}
              <i className="under" style={{ height: `${Math.min(v, limit)}%` }} />
            </div>
          ))}
          <div className="ceiling-line" style={{ bottom: `${limit}%` }}>
            <span>{limit >= highest ? "What you pay for today" : "Your new limit"}</span>
          </div>
        </div>
        <div className="ceiling-ticks" aria-hidden="true">
          {DAY.map((_, h) => <span key={h}>{h % 6 === 0 ? `${String(h).padStart(2, "0")}:00` : ""}</span>)}
        </div>
      </div>
      <label className="field">
        Drag to move the line
        <input type="range" className="demo-slider" min={55} max={highest} value={limit} onChange={(e) => setLimit(Number(e.target.value))} />
      </label>
      <p aria-live="polite">
        {above === 0
          ? "The grid company charges for the tallest bar. One busy hour sets the price for the whole month."
          : `${above === 1 ? "One hour is" : `${above} hours are`} above the line. Run some of that work at a quieter time and you pay for the line instead of the tallest bar.`}
      </p>
    </div>
  );
}

export default function HomePage({ state, busy, onExample }: { state: State; busy: boolean; onExample: () => void }) {
  const confirmed = !!state.data?.confirmed;
  const next = state.plan && confirmed
    ? { href: PATHS.report, text: "Open your report" }
    : state.data
      ? { href: PATHS.data, text: confirmed ? "See your data" : "Continue with your files" }
      : { href: PATHS.data, text: "Upload your data" };

  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <h1>Your power fee is set by your busiest hours.</h1>
          <p className="lead">
            Powerfull shows what drives those hours, what to change, and lets you trade spare power with companies on your
            local grid.
          </p>
          <div className="row">
            <Button asChild size="lg">
              <a href={next.href}>{!state.data && <Upload />}{next.text}</a>
            </Button>
            <Button size="lg" variant="outline" disabled={busy} onClick={onExample}>Try the example company</Button>
          </div>
          <p className="small">No energy knowledge needed. Advice only: nothing is controlled automatically.</p>
        </div>
        <CeilingDemo />
      </section>

      <section className="panel how">
        <ol className="path">
          <li>
            <strong>Upload your electricity data</strong>
            <span className="small">Meter readings, plus any invoices or machine lists. Any format, several files.</span>
          </li>
          <li>
            <strong>Get your report</strong>
            <span className="small">What drives your peaks, what to do about it and what it could be worth.</span>
          </li>
          <li>
            <strong>Trade on your local grid</strong>
            <span className="small">Your power agent suggests when to buy or sell. You accept or decline.</span>
          </li>
        </ol>
      </section>
    </>
  );
}
