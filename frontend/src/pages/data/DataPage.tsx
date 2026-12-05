import { api, type State } from "../../api";
import type { Run } from "../../App";
import { Disclosure, Notice, Tag } from "../../components/bits";
import { Button } from "../../components/ui/button";
import CheckData from "./CheckData";
import Dropzone from "./Dropzone";
import Overview from "./Overview";

/** Upload, then check how the files were read, then see the analysis. */
export default function DataPage({ state, run, busy, onNext }: { state: State; run: Run; busy: boolean; onNext: () => void }) {
  const data = state.data;
  if (data && (!data.confirmed || !data.overview)) return <CheckData state={state} run={run} busy={busy} />;
  if (data) return <Overview state={state} run={run} busy={busy} onNext={onNext} />;

  return (
    <>
      <div className="page-head">
        <h1>Upload your electricity data</h1>
        <p className="lead">
          Start with your consumption hour by hour (or every 15 minutes), ideally 12 months. You can usually download it
          from your grid company's customer portal.
        </p>
      </div>
      <Dropzone run={run} busy={busy} />
      <p className="small">
        Add invoices, machine lists, schedules, photos of rating plates or your own notes too. The more you upload, the
        fewer questions you get.
      </p>
      {state.problems.map((p) => <Notice tone="warn" key={p}>{p}</Notice>)}

      <section className="panel">
        <h2>No file at hand?</h2>
        <div className="row">
          <Button variant="outline" disabled={busy} onClick={() => run(api.sandbox, "Reading the example company's files…")}>
            Try the example company
          </Button>
          <span className="grow small" style={{ minWidth: 240 }}>
            An electronics factory with a year of readings, meters on single machines, an invoice, a machine list and
            requirements. <Tag kind="invented" />
          </span>
        </div>
        <div className="row divided">
          <Button variant="outline" disabled={busy} onClick={() => run(api.sample, "Fetching the sample data…")}>
            Use real sample data
          </Button>
          <span className="grow small" style={{ minWidth: 240 }}>
            Real meter readings from a factory in Ireland, May to December 2025. <Tag kind="measured" />
          </span>
        </div>
        <div className="divided">
          <Disclosure summary="What should a meter file look like?">
            <p>One column with date and time and one with consumption. Meters on single machines can be in their own columns.</p>
            <pre className="example">{`Timestamp,Total consumption (kWh),Compressor (kWh)
2025-01-07 06:00,182.4,21.0
2025-01-07 07:00,305.9,44.5`}</pre>
          </Disclosure>
        </div>
      </section>
    </>
  );
}
