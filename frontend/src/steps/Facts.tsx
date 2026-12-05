import { api, type Fact, type State } from "../api";
import type { Run } from "../App";

const CATEGORIES: [Fact["category"], string][] = [
  ["equipment", "Utrustning"],
  ["operation", "Drift och tider"],
  ["constraint", "Får inte påverkas"],
  ["tariff", "Elnätsavgift"],
  ["site", "Plats"],
  ["other", "Övrigt"],
];

/** What the documents say about the company. Only ticked facts are used. */
export default function Facts({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const data = state.data!;

  return (
    <>
      {data.unread > 0 && (
        <section className="card">
          <h2>Låt AI:n läsa underlaget</h2>
          <p>
            {data.unread === 1 ? "En fil" : `${data.unread} filer`} kan läsas efter uppgifter om utrustning, tider, krav och
            elnätsavgift. Ju mer som framgår där, desto färre frågor får ni.
          </p>
          {state.ai.enabled ? (
            <>
              <div className="small">{state.ai.document_notice}</div>
              <div>
                <button className="primary" disabled={busy}
                  onClick={() => run(api.readDocuments, "AI:n läser underlaget. Det kan ta en minut…")}>
                  Läs med AI
                </button>
              </div>
            </>
          ) : (
            <div className="small">Det går inte utan en AI-nyckel i .env.</div>
          )}
        </section>
      )}

      {data.facts.length > 0 && (
        <section className="card">
          <h2>Det här hittade vi i era underlag</h2>
          <div className="small">Bara ikryssade uppgifter används. Avmarkera det som är fel eller gammalt.</div>
          {CATEGORIES.map(([category, title]) => {
            const facts = data.facts.filter((f) => f.category === category);
            if (!facts.length) return null;
            return (
              <div key={category}>
                <h4>{title}</h4>
                {facts.map((f) => (
                  <label key={f.id} className="check fact">
                    <input type="checkbox" checked={f.use} disabled={busy}
                      onChange={(e) => run(() => api.fact(f.id, e.target.checked), "Sparar…")} />
                    <span>
                      {f.statement}
                      <span className="small block">{f.file}: ”{f.quote}”</span>
                      {!f.verified && <span className="small block warning">Kontrollera själva. {f.problem}</span>}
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
