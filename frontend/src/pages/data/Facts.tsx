import { Sparkles } from "lucide-react";
import { api, type Fact, type State } from "../../api";
import type { Run } from "../../App";
import { Button } from "../../components/ui/button";

const CATEGORIES: [Fact["category"], string][] = [
  ["equipment", "Equipment"],
  ["operation", "Operation and hours"],
  ["constraint", "Must not be affected"],
  ["tariff", "Grid fee"],
  ["site", "Location"],
  ["other", "Other"],
];

/** What the documents say about the company. Only ticked facts are used. */
export default function Facts({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const data = state.data!;

  return (
    <>
      {data.unread > 0 && (
        <section className="panel" id="read-documents">
          <h2>Let the AI read your documents</h2>
          <p>
            {data.unread === 1 ? "One file" : `${data.unread} files`} can be read for facts about equipment, hours,
            requirements and the grid fee. The more they show, the fewer questions you get.
          </p>
          {state.ai.enabled ? (
            <>
              <div className="small">{state.ai.document_notice}</div>
              <Button disabled={busy} onClick={() => run(api.readDocuments, "The AI is reading your documents. This can take a minute…")}>
                <Sparkles /> Read with AI
              </Button>
            </>
          ) : (
            <div className="small">This needs an AI key in the .env file.</div>
          )}
        </section>
      )}

      {data.facts.length > 0 && (
        <section className="panel">
          <h2>What we found in your documents</h2>
          <div className="small">Only ticked facts are used. Untick anything that is wrong or out of date.</div>
          {CATEGORIES.map(([category, title]) => {
            const facts = data.facts.filter((f) => f.category === category);
            if (!facts.length) return null;
            return (
              <div key={category} className="stack tight">
                <h4>{title}</h4>
                {facts.map((f) => (
                  <label key={f.id} className="check">
                    <input type="checkbox" checked={f.use} disabled={busy}
                      onChange={(e) => run(() => api.fact(f.id, e.target.checked), "Saving…")} />
                    <span>
                      {f.statement}
                      <span className="small" style={{ display: "block", overflowWrap: "anywhere" }}>{f.file}: “{f.quote}”</span>
                      {!f.verified && <span className="small warning-line" style={{ display: "block" }}>Please check this yourself. {f.problem}</span>}
                    </span>
                  </label>
                ))}
              </div>
            );
          })}
        </section>
      )}
    </>
  );
}
