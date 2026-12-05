/** The frame around every page: the three steps, help, and what is happening right now. */
import { Check, CircleAlert, HelpCircle, LoaderCircle, RotateCcw, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import type { State } from "../api";
import { PATHS, type Route } from "../router";
import { Button } from "./ui/button";
import { Sheet } from "./ui/sheet";

export function Brand() {
  return (
    <a className="brand" href={PATHS.home}>
      <svg className="brand-mark" viewBox="0 0 28 28" aria-hidden="true"><path fill="white" d="M9 6h6.5a5.5 5.5 0 0 1 0 11H13v5H9zm4 4v3h2.5a1.5 1.5 0 0 0 0-3z" /></svg>
      Powerfull
    </a>
  );
}

function sourceText(state: State): string {
  const data = state.data!;
  if (data.source === "sandbox") return "Example company";
  if (data.source === "sample") return "Sample data";
  return data.files.length === 1 ? data.files[0].name : `${data.files.length} files`;
}

/** The product in the order it is used. The questions are part of getting to the report. */
function Steps({ route, state }: { route: Route; state: State | null }) {
  const confirmed = !!state?.data?.confirmed;
  const steps: { to: Route; label: string; done: boolean; here: boolean }[] = [
    { to: "data", label: "Your data", done: confirmed, here: route === "data" },
    { to: "report", label: "Report", done: confirmed && !!state?.plan, here: route === "report" || route === "questions" },
    { to: "market", label: "Marketplace", done: false, here: route === "market" },
  ];
  return (
    <nav className="steps" aria-label="Main">
      <ol>
        {steps.map((step, i) => (
          <li key={step.to}>
            <a href={PATHS[step.to]} aria-current={step.here ? "page" : undefined}>
              <span className="step-mark" aria-hidden="true">{step.done && !step.here ? <Check /> : i + 1}</span>
              {step.label}
              {step.done && <span className="sr-only">, done</span>}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

const GLOSSARY: [string, string][] = [
  ["Power (kW)", "How fast you use electricity at one moment. Many machines running together means high power."],
  ["Energy (kWh)", "How much you use over time. Drawing 1 kW for one hour is 1 kWh."],
  ["Peak", "Your highest hour in a month, or the average of the highest days, depending on your grid company."],
  ["Power fee", "What the grid company charges for that peak, in SEK per kW and month. It comes on top of what you pay for energy."],
  ["Subscribed power", "A ceiling written into some grid contracts. Going above it costs extra."],
  ["Local grid", "The part of the electricity network you share with your neighbours. It can only carry so much at once."],
  ["Power limit", "The most power a company means to draw on the shared grid. In this demonstration it is an assumption, and spare room under it can be traded."],
  ["Moving use", "Running something at another hour. You use the same energy, but your peak gets lower."],
];

export function Shell({ route, state, busy, onStartOver, children }: {
  route: Route;
  state: State | null;
  busy: boolean;
  onStartOver: () => void;
  children: ReactNode;
}) {
  const [help, setHelp] = useState(false);

  return (
    <>
      <header className="appbar">
        <div className="appbar-inner">
          <Brand />
          <Steps route={route} state={state} />
          <div className="appbar-end">
            {state?.data && (
              <>
                <span className="source" title="What you are looking at">{sourceText(state)}</span>
                <Button variant="ghost" size="sm" disabled={busy} onClick={onStartOver} aria-label="Start over">
                  <RotateCcw /> <span className="label">Start over</span>
                </Button>
              </>
            )}
            <Button variant="ghost" size="icon" aria-label="Words explained" title="Words explained" onClick={() => setHelp(true)}>
              <HelpCircle />
            </Button>
          </div>
        </div>
      </header>
      <main className="page">{children}</main>
      <Sheet open={help} onClose={() => setHelp(false)} title="Words explained">
        <dl className="glossary">
          {GLOSSARY.map(([term, text]) => (
            <div key={term}><dt>{term}</dt><dd>{text}</dd></div>
          ))}
        </dl>
        <p className="small" style={{ marginTop: 24 }}>
          Powerfull gives advice only. It controls no equipment. Check safety and production requirements before you change anything.
        </p>
      </Sheet>
    </>
  );
}

/** What is running now, and what went wrong. */
export function Status({ busy, error, onDismiss }: { busy: string | null; error: string | null; onDismiss: () => void }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    setSeconds(0);
    if (!busy) return;
    const timer = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  return (
    <div className="toaster">
      {busy && (
        <div className="toast" role="status">
          <LoaderCircle className="spin" aria-hidden="true" />
          <div className="grow">{busy}</div>
          {seconds >= 5 && <span className="elapsed" aria-hidden="true">{seconds} s</span>}
        </div>
      )}
      {error && (
        <div className="toast bad" role="alert">
          <CircleAlert aria-hidden="true" />
          <div className="grow">{error}</div>
          <button type="button" onClick={onDismiss} aria-label="Dismiss"><X size={18} /></button>
        </div>
      )}
    </div>
  );
}
