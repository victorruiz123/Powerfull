import type { State } from "../api";

/** Shown wherever amounts of money are: what they rest on. */
export default function Assumptions({ state }: { state: State }) {
  if (!state.assumptions.length) return null;
  return (
    <div className="notice warn">
      {state.assumptions.map((text) => <p key={text}>{text}</p>)}
    </div>
  );
}
