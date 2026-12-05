import { useEffect, useState } from "react";
import { api, type State } from "./api";
import DataStep from "./steps/DataStep";
import QuestionsStep from "./steps/QuestionsStep";
import ResultStep from "./steps/ResultStep";

const STEPS = ["Er data", "Frågor", "Förslag"];

/** Runs one server call and shows `busy` while waiting. */
export type Run = (call: () => Promise<State>, busy: string) => Promise<State | null>;

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run: Run = async (call, text) => {
    setBusy(text);
    setError(null);
    try {
      const next = await call();
      setState(next);
      return next;
    } catch (e) {
      setError((e as Error).message);
      return null;
    } finally {
      setBusy(null);
    }
  };

  useEffect(() => {
    run(api.state, "Läser in…").then((s) => s?.data?.confirmed && setStep(s.plan ? 2 : s.interview ? 1 : 0));
  }, []);

  const goTo = (next: number) => {
    setError(null);
    setStep(next);
    window.scrollTo({ top: 0 });
  };

  // Nothing is analysed until the user has approved how the file was read.
  const confirmed = !!state?.data?.confirmed;
  const reachable = [true, confirmed, confirmed && !!state?.plan];

  const startOver = async () => {
    if (!window.confirm("Ta bort uppladdad data, svar och förslag och börja om?")) return;
    if (await run(api.reset, "Rensar…")) goTo(0);
  };

  const askQuestions = async () => {
    goTo(1);
    if (!state || state.interview) return;
    const next = await run(api.questions, "AI:n går igenom underlaget och ser vad som saknas…");
    // Nothing to ask and the fee is the company's own: go straight to the proposal.
    if (next?.interview && !next.interview.questions.length && next.own_fee) {
      if (await run(() => api.plan({}), "Underlaget räcker. AI:n tar fram ett förslag…")) goTo(2);
    }
  };

  return (
    <div className="page">
      <header className="header">
        <div className="brand"><span className="brand-mark" />Kapa effekttoppen</div>
        {state?.data && <button className="link" onClick={startOver} disabled={!!busy}>Börja om</button>}
      </header>

      <nav className="steps" aria-label="Steg">
        {STEPS.map((label, i) => (
          <button key={label} onClick={() => goTo(i)} disabled={!reachable[i] || !!busy} aria-current={step === i ? "step" : undefined}>
            <span>{i + 1}</span>{label}
          </button>
        ))}
      </nav>

      {error && <div className="notice bad" role="alert">{error}</div>}
      {busy && <div className="notice working" role="status"><span className="spinner" />{busy}</div>}

      {state && step === 0 && <DataStep state={state} run={run} busy={!!busy} onNext={askQuestions} />}
      {state && step === 1 && confirmed && <QuestionsStep state={state} run={run} busy={!!busy} onDone={() => goTo(2)} />}
      {state && step === 2 && confirmed && state.plan && <ResultStep state={state} run={run} busy={!!busy} />}
    </div>
  );
}
