import { useEffect, useState } from "react";
import { api, type State, type Tariff } from "../api";
import type { Run } from "../App";
import { Notice } from "../components/bits";
import { Button } from "../components/ui/button";
import { parseNumber } from "../format";
import { go } from "../router";
import Assumptions from "./Assumptions";
import Missing from "./Missing";

/** The agents that write the report, in the order they work (see backend/energy/agents.py). */
const AGENTS: [string, string][] = [
  ["Peak analyst", "why your peaks happen"],
  ["Contract adviser", "your fee and grid contract"],
  ["Operations analyst", "nights, weekends and control"],
  ["Action engineer", "what could be changed"],
  ["Safety reviewer", "removes anything that breaks your requirements"],
  ["Report editor", "puts it together"],
];

export default function QuestionsPage({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const [answers, setAnswers] = useState<Record<string, string>>(state.answers);
  const [fee, setFee] = useState(String(state.tariff.fee));
  const [writing, setWriting] = useState(false);
  const interview = state.interview;

  // New questions from the server replace what was typed for the old ones.
  const key = interview?.questions.map((q) => q.question).join("|");
  useEffect(() => setAnswers(state.answers), [key]);
  useEffect(() => setFee(String(state.tariff.fee)), [state.tariff.fee]);

  const saveTariff = (change: Partial<Tariff>, own?: boolean) =>
    run(() => api.tariff({ ...state.tariff, ...change }, own), "Recalculating…");
  const feeValue = parseNumber(fee);
  const feeOk = feeValue >= 0 && feeValue <= 10000;

  const analyse = async () => {
    if (feeValue !== state.tariff.fee && !(await saveTariff({ fee: feeValue }))) return;
    setWriting(true);
    window.scrollTo({ top: 0 });
    const next = await run(() => api.plan(answers), "The AI agents are going through your answers and data. This often takes one to two minutes…");
    setWriting(false);
    if (next && window.location.hash === "#/questions") go("report");
  };

  const answered = (interview?.questions ?? []).filter((q) => answers[q.id]?.trim()).length;
  const newQuestions = () => {
    if (answered && !window.confirm("New questions remove what you have answered. Continue?")) return;
    run(api.questions, "The AI is writing new questions…");
  };

  const none = interview && !interview.questions.length;

  if (writing) {
    return (
      <>
        <div className="page-head">
          <h1>Preparing your report</h1>
          <p className="lead">
            Six AI agents read the same material. The program does all the arithmetic. This often takes one to two minutes.
          </p>
        </div>
        <section className="panel">
          <ol className="path">
            {AGENTS.map(([name, task]) => (
              <li key={name}><strong>{name}</strong><span className="small">{task}</span></li>
            ))}
          </ol>
        </section>
      </>
    );
  }

  return (
    <>
      <div className="page-head">
        <h1>{none ? "No questions needed" : "A few things your files don't show"}</h1>
        <p className="lead">
          {none
            ? "Your meter data and documents are enough for a report. Check the power fee and carry on."
            : "We only ask about what is not in your files. Answer in your own words and skip what you don't know."}
        </p>
      </div>

      <section className="panel">
        <h2>Your power fee</h2>
        <div className="small">
          {state.tariff_source
            ? `Taken from ${state.tariff_source.file}: “${state.tariff_source.quote}” Check that it is right.`
            : "It is on your grid invoice. Don't know it? Keep the example value; the amounts in SEK will then be rough."}
        </div>
        <div className="field-grid">
          <label className="field">SEK per kW and month
            <input type="text" inputMode="decimal" value={fee} aria-invalid={!feeOk} onChange={(e) => setFee(e.target.value)} />
          </label>
          <label className="field">The fee is based on
            <select value={state.tariff.basis} disabled={busy} onChange={(e) => saveTariff({ basis: e.target.value as Tariff["basis"] })}>
              <option value="max">The month's highest hour</option>
              <option value="top3">Average of the three highest days</option>
            </select>
          </label>
          <label className="field">Which hours count?
            <select value={state.tariff.window} disabled={busy} onChange={(e) => saveTariff({ window: e.target.value as Tariff["window"] })}>
              <option value="all">All hours</option>
              <option value="weekdays_6_22">Only weekdays 06:00–22:00</option>
            </select>
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={state.own_fee} disabled={busy || !feeOk}
            onChange={(e) => saveTariff({ fee: feeValue }, e.target.checked)} />
          <span>These figures are from our own grid invoice</span>
        </label>
        {!feeOk && <Notice tone="bad">Write the fee as a number from 0 to 10,000.</Notice>}
      </section>

      <Assumptions state={state} />

      {/* the fee has its own panel above */}
      <Missing state={state} run={run} busy={busy} skip={["fee"]} before={() => api.keepAnswers(answers)} />

      {!state.plan && Object.keys(state.answers).length > 0 && interview && (
        <Notice role="status">Your earlier answers are kept. Change what you need to and create the report.</Notice>
      )}

      {!interview && !busy && (
        <div className="empty">
          <h2>No questions yet</h2>
          <p>The AI reads your material and asks only about what is missing.</p>
          <Button onClick={() => run(api.questions, "The AI is writing questions…")}>Create questions</Button>
        </div>
      )}

      {interview && (
        <>
          {interview.note && <Notice tone="warn">{interview.note}</Notice>}
          {interview.intro && <p className="lead">{interview.intro}</p>}

          {interview.questions.map((q, i) => (
            <section className="panel" key={q.id}>
              <h3><label htmlFor={q.id}>{i + 1}. {q.question}</label></h3>
              {q.why && <div className="small">{q.why}</div>}
              <textarea id={q.id} rows={2} maxLength={2000} value={answers[q.id] ?? ""}
                placeholder={q.example ? `For example: ${q.example}` : ""}
                onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
            </section>
          ))}

          <div className="actionbar">
            <p>
              {interview.questions.length > 0 ? `${answered} of ${interview.questions.length} answered` : "Ready when you are."}
              {interview.questions.length > 0 && (
                <span className="small" style={{ display: "block", fontWeight: 500 }}>
                  Tip: write power with its unit, for example “the oven draws 80 kW”. Then we can calculate with it.
                </span>
              )}
            </p>
            <div className="row">
              {state.plan && <Button variant="ghost" onClick={() => go("report")}>Back to the report</Button>}
              <Button variant="ghost" disabled={busy} onClick={newQuestions}>New questions</Button>
              <Button size="lg" onClick={analyse} disabled={busy || !feeOk}>{state.plan ? "Create a new report" : "Create the report"}</Button>
            </div>
          </div>
        </>
      )}
    </>
  );
}
