import { useCallback, useEffect, useRef, useState } from "react";
import { api, type State } from "./api";
import { Shell, Status } from "./components/shell";
import { Button } from "./components/ui/button";
import DataPage from "./pages/data/DataPage";
import HomePage from "./pages/HomePage";
import MarketPage from "./pages/market/MarketPage";
import QuestionsPage from "./pages/QuestionsPage";
import ReportPage from "./pages/report/ReportPage";
import { go, useRoute } from "./router";

/** Runs one server call and shows `busy` while waiting. */
export type Run = (call: () => Promise<State>, busy: string) => Promise<State | null>;

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { route, replace } = useRoute();
  const current = useRef(route);
  current.current = route;

  const run: Run = useCallback(async (call, text) => {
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
  }, []);

  useEffect(() => {
    run(api.state, "Loading…");
  }, [run]);

  useEffect(() => setError(null), [route]);

  const confirmed = !!state?.data?.confirmed;

  // Nothing is analysed until the user has approved how the files were read.
  useEffect(() => {
    if (!state || busy) return;
    if ((route === "questions" || route === "report") && !confirmed) replace("data");
    else if (route === "report" && !state.plan) replace("questions");
  }, [state, busy, route, confirmed, replace]);

  const startOver = async () => {
    if (!window.confirm("Remove the uploaded data, your answers and the report, and start over?")) return;
    if (await run(api.reset, "Removing…")) go("data");
  };

  const askQuestions = async () => {
    go("questions");
    if (!state || state.interview) return;
    const next = await run(api.questions, "The AI is reading your material to see what is missing…");
    // Nothing to ask and the fee is the company's own: go straight to the report.
    if (next?.interview && !next.interview.questions.length && next.own_fee) {
      if ((await run(() => api.plan({}), "Nothing to ask. The AI agents are preparing your report…")) && current.current === "questions") {
        go("report");
      }
    }
  };

  const tryExample = async (stay?: "market") => {
    // an example never replaces files the user has uploaded without asking
    if (state?.data && state.data.source === "upload" && !window.confirm("Replace your uploaded files with the example company?")) return;
    if (!stay) go("data");
    await run(api.sandbox, "Reading the example company's files…");
  };

  const shared = { run, busy: !!busy };
  let page;
  if (route === "market") page = <MarketPage state={state} busy={!!busy} onExample={() => tryExample("market")} />;
  else if (!state) {
    page = busy ? (
      <div className="stack" aria-hidden="true"><div className="skeleton" /><div className="skeleton" style={{ minHeight: 320 }} /></div>
    ) : (
      <div className="empty">
        <h1>Powerfull could not load</h1>
        <p>Check that the app is still running, then try again.</p>
        <Button onClick={() => run(api.state, "Loading…")}>Try again</Button>
      </div>
    );
  } else if (route === "home") page = <HomePage state={state} busy={!!busy} onExample={() => tryExample()} />;
  else if (route === "data") page = <DataPage state={state} {...shared} onNext={askQuestions} />;
  else if (route === "questions" && confirmed) page = <QuestionsPage state={state} {...shared} />;
  else if (route === "report" && confirmed && state.plan) page = <ReportPage state={state} {...shared} />;

  return (
    <>
      <Shell route={route} state={state} busy={!!busy} onStartOver={startOver}>{page}</Shell>
      <Status busy={busy} error={error} onDismiss={() => setError(null)} />
    </>
  );
}
