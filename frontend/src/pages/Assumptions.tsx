import type { State } from "../api";
import { Notice } from "../components/bits";

/** Shown wherever amounts of money are: what they rest on. */
export default function Assumptions({ state }: { state: State }) {
  if (!state.assumptions.length) return null;
  return (
    <Notice tone="warn">
      {state.assumptions.map((text) => <p key={text}>{text}</p>)}
    </Notice>
  );
}
