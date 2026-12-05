/** What the company's day, and its actions, mean for the grid it shares with its neighbours. */
import { Shuffle } from "lucide-react";
import type { State } from "../../api";
import { Tag } from "../../components/bits";
import HourBars from "../../components/hours";
import { Button } from "../../components/ui/button";
import { Legend } from "../../charts";
import { clock, kw } from "../../format";
import { PATHS } from "../../router";

const list = (names: string[]) => (names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : names[0]);

export default function LocalGridPanel({ state }: { state: State }) {
  const grid = state.local_grid;
  if (!grid) return null;
  const hour = grid.busiest_hour;
  const relief = grid.relief_chosen;
  const total = grid.you[hour] + grid.others[hour];
  const chosen = !!grid.after;
  // a mark only where the actions change something, so the hours that move stand out
  const marks = grid.after?.map((v, h) => (Math.abs(v - grid.you[h]) >= 5 ? v + grid.others[h] : null)) ?? null;

  return (
    <section>
      <h2 className="section-title">You and your local grid</h2>
      <div className="panel">
        <div className="panel-head">
          <div>
            <h3>
              {!chosen
                ? `The grid is busiest at ${clock(hour)}.`
                : relief >= 1
                  ? `Your actions take ${kw(relief)} off the grid at ${clock(hour)}, its busiest hour.`
                  : relief <= -1
                    ? `Your actions add ${kw(-relief)} at ${clock(hour)}, the grid's busiest hour.`
                    : `Your actions do not change your use at ${clock(hour)}, the grid's busiest hour.`}
            </h3>
            <p className="small">
              A usual working day in your latest weeks of data, on {grid.name}, which you share with {list(grid.companies)}. All
              companies together draw {kw(total)} then, and you are {kw(grid.you[hour])} of it.
            </p>
          </div>
          <Tag kind="invented">Invented neighbours</Tag>
        </div>
        <Legend items={[
          { name: "You", color: "var(--s-today)" },
          { name: "Neighbours", color: "var(--baseline)" },
          ...(marks ? [{ name: "With your actions", color: "var(--success)", shape: "line" as const }] : []),
        ]} />
        <HourBars
          label={`Power on the local grid hour by hour. Busiest at ${clock(hour)} with ${kw(total)}.`}
          columns={grid.you.map((v, h) => [{ value: grid.others[h], tone: "others" }, { value: v, tone: "you" }])}
          marks={marks}
          tip={(h) => (
            <>
              <div>Grid total {kw(grid.you[h] + grid.others[h])}</div>
              <div>You {kw(grid.you[h])}</div>
              {grid.after && <div>You with your actions {kw(grid.after[h])}</div>}
            </>
          )} />
        <div className="grid-next no-print">
          <p>
            <strong>Have room to spare, or short at some hour?</strong>{" "}
            <span className="small">See what your power agent suggests you trade with these companies.</span>
          </p>
          <Button asChild><a href={PATHS.market}><Shuffle />Open the marketplace</a></Button>
        </div>
      </div>
    </section>
  );
}
