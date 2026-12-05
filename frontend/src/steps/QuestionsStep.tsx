import { useEffect, useState } from "react";
import { api, type State, type Tariff } from "../api";
import type { Run } from "../App";
import Assumptions from "./Assumptions";

export default function QuestionsStep({ state, run, busy, onDone }: { state: State; run: Run; busy: boolean; onDone: () => void }) {
  const [answers, setAnswers] = useState<Record<string, string>>(state.answers);
  const [fee, setFee] = useState(String(state.tariff.fee).replace(".", ","));
  const interview = state.interview;

  // New questions from the server replace what was typed for the old ones.
  const key = interview?.questions.map((q) => q.question).join("|");
  useEffect(() => setAnswers(state.answers), [key]);

  const saveTariff = (change: Partial<Tariff>, own?: boolean) =>
    run(() => api.tariff({ ...state.tariff, ...change }, own), "Räknar om…");
  const feeValue = Number(fee.replace(",", "."));
  const feeOk = fee.trim() !== "" && feeValue >= 0 && feeValue <= 10000;

  const analyse = async () => {
    if (feeValue !== state.tariff.fee && !(await saveTariff({ fee: feeValue }))) return;
    if (await run(() => api.plan(answers), "AI:n går igenom era svar och datan. Det tar oftast en halv minut…")) onDone();
  };

  const answered = Object.values(answers).filter((a) => a.trim()).length;

  return (
    <main className="stack">
      <div>
        <h1>{interview && !interview.questions.length ? "Inga frågor behövs" : "Det här saknas i underlaget"}</h1>
        <p>
          {interview && !interview.questions.length
            ? "Mätdatan och era underlag räcker för ett förslag. Kontrollera effektavgiften och gå vidare."
            : "Vi frågar bara om det som inte framgår av filerna. Skriv med egna ord och hoppa över det ni inte vet."}
        </p>
      </div>

      <section className="card">
        <h2>Er effektavgift</h2>
        <div className="small">
          {state.tariff_source
            ? `Hämtad ur ${state.tariff_source.file}: ”${state.tariff_source.quote}” Kontrollera att den stämmer.`
            : "Står på elnätsfakturan. Vet ni inte? Behåll exempelvärdet, så blir kronbeloppen ungefärliga."}
        </div>
        <div className="form columns">
          <label>Kronor per kW och månad
            <input type="text" inputMode="decimal" value={fee} aria-invalid={!feeOk} onChange={(e) => setFee(e.target.value)} />
          </label>
          <label>Avgiften räknas på
            <select value={state.tariff.basis} disabled={busy} onChange={(e) => saveTariff({ basis: e.target.value as Tariff["basis"] })}>
              <option value="max">Månadens högsta timme</option>
              <option value="top3">Snittet av de tre högsta dagarna</option>
            </select>
          </label>
          <label>Vilka timmar räknas?
            <select value={state.tariff.window} disabled={busy} onChange={(e) => saveTariff({ window: e.target.value as Tariff["window"] })}>
              <option value="all">Alla timmar</option>
              <option value="weekdays_6_22">Bara vardagar 06–22</option>
            </select>
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={state.own_fee} disabled={busy || !feeOk}
            onChange={(e) => saveTariff({ fee: feeValue }, e.target.checked)} />
          Siffrorna kommer från vår egen elnätsfaktura
        </label>
      </section>

      <Assumptions state={state} />

      {!interview && !busy && (
        <div><button className="primary" onClick={() => run(api.questions, "AI:n skriver frågor…")}>Skapa frågor</button></div>
      )}

      {interview && (
        <>
          {interview.note && <div className="notice warn">{interview.note}</div>}
          {interview.intro && <div className="notice">{interview.intro}</div>}

          {interview.questions.map((q, i) => (
            <section className="card" key={q.id}>
              <label className="question" htmlFor={q.id}>{i + 1}. {q.question}</label>
              {q.why && <div className="small">{q.why}</div>}
              <textarea id={q.id} rows={2} maxLength={2000} value={answers[q.id] ?? ""} placeholder={q.example ? `T.ex. ${q.example}` : ""}
                onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
            </section>
          ))}

          <div className="stack tight">
            {interview.questions.length > 0 && (
              <div className="small">Tips: skriv effekten med enhet, till exempel ”ugnen drar 80 kW”. Då kan vi räkna på den.</div>
            )}
            <div className="row">
              <button className="primary" onClick={analyse} disabled={busy || !feeOk}>Visa förslag →</button>
              {interview.questions.length > 0 && <span className="small">{answered} av {interview.questions.length} besvarade</span>}
              <button className="link" disabled={busy} onClick={() => run(api.questions, "AI:n skriver nya frågor…")}>Nya frågor</button>
            </div>
          </div>
        </>
      )}
    </main>
  );
}
