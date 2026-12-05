import type { Need, State } from "../api";
import type { Run } from "../App";
import Dropzone from "./data/Dropzone";

interface Props {
  state: State;
  run: Run;
  busy: boolean;
  /** Needs that the page already covers in another way. */
  skip?: Need["id"][];
  /** What the AI says it would need to know. */
  alsoAsked?: string[];
  before?: () => Promise<unknown>;
}

/** Asks for the data that would let more be calculated, with a place to put it. */
export default function Missing({ state, run, busy, skip = [], alsoAsked = [], before }: Props) {
  const needs = state.needs.filter((n) => !skip.includes(n.id));
  if (!needs.length && !alsoAsked.length) return null;
  return (
    <section className="panel">
      <h2>Add more, and we can calculate more</h2>
      <div className="small">What you have already answered is kept.</div>
      <ul>
        {needs.map((n) => (
          <li key={n.id}><strong>{n.title}</strong><div>{n.text}</div></li>
        ))}
      </ul>
      {alsoAsked.length > 0 && (
        <>
          <h4>The AI would also like to know</h4>
          <ul>{alsoAsked.map((q) => <li key={q}>{q}</li>)}</ul>
          <div className="small">Know the answers? Write them under “Something wrong or missing?” further down.</div>
        </>
      )}
      {needs.some((n) => n.upload) && <Dropzone run={run} busy={busy} before={before} compact />}
    </section>
  );
}
