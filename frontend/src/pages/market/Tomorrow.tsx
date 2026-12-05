/** The planned day: your power against your limit, when to trade, and how busy the grid is. */
import { useState } from "react";
import { Legend } from "../../charts";
import HourBars from "../../components/hours";
import { Button } from "../../components/ui/button";
import { clock, kw, num } from "../../format";
import type { Market, Suggestion } from "./api";

/** Trades that overlap in time get their own row. */
function rows(trades: Suggestion[]): Suggestion[][] {
  const out: Suggestion[][] = [];
  for (const trade of trades) {
    const free = out.find((row) => row.every((other) => other.to <= trade.from || other.from >= trade.to));
    if (free) free.push(trade);
    else out.push([trade]);
  }
  return out;
}

export default function Tomorrow({ data, day, onPick }: { data: Market; day: string; onPick: (id: string) => void }) {
  const [table, setTable] = useState(false);
  const limit = data.limit.kw;
  const total = data.grid.total;
  const highest = Math.max(...total);
  const at = (hour: number) => data.suggestions.filter((t) => hour >= t.from && hour < t.to);

  return (
    <section className="panel mk-day">
      <div className="panel-head">
        <div>
          <h2>Your power on {day}</h2>
          <p className="small">
            The most you are likely to draw each hour, from your last {data.you.days} working days.
          </p>
        </div>
        <Button variant="link" size="inline" className="small" onClick={() => setTable(!table)}>
          {table ? "Show chart" : "Show as table"}
        </Button>
      </div>

      {table ? (
        <div className="tbl-wrap">
          <table className="tbl">
            <thead>
              <tr><th>Hour</th><th className="num">You, usually</th><th className="num">You, at most</th><th className="num">Whole grid</th><th>Trade</th></tr>
            </thead>
            <tbody>
              {data.you.high.map((v, h) => (
                <tr key={h}>
                  <td>{clock(h)}</td><td className="num">{kw(data.you.typical[h])}</td><td className="num">{kw(v)}</td>
                  <td className="num">{kw(total[h])}</td>
                  <td>{at(h).map((t) => `${t.kind === "buy" ? "Buy" : "Sell"} ${kw(t.kw)}`).join(", ") || "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <Legend items={[
            { name: "Up to your limit", color: "var(--baseline)" },
            { name: "Above your limit", color: "var(--excess)" },
            { name: "Your power limit", shape: "dash" },
            ...(data.suggestions.some((s) => s.kind === "buy") ? [{ name: "Hours to buy", color: "var(--primary)" }] : []),
            ...(data.suggestions.some((s) => s.kind === "sell") ? [{ name: "Hours to sell", color: "var(--success)" }] : []),
          ]} />
          <HourBars
            label={`Your likely highest power each hour on ${day}, with your limit of ${kw(limit)}.`}
            columns={data.you.high.map((v) => [{ value: Math.min(v, limit), tone: "under" }, { value: v - limit, tone: "over" }])}
            limit={{ value: limit, text: `Limit ${kw(limit)}` }}
            tip={(h) => (
              <>
                <div>At most {kw(data.you.high[h])}</div>
                <div>Usually {kw(data.you.typical[h])}</div>
                {at(h).map((t) => <div key={t.id}>{t.kind === "buy" ? "Buy" : "Sell"} {kw(t.kw)}, {t.company}</div>)}
              </>
            )} />

          {data.suggestions.length > 0 && (
            <div className="mk-lane">
              <span className="mk-lane-name">Trades</span>
              <div className="mk-lane-rows">
                {rows(data.suggestions).map((row, i) => (
                  <div key={i} className="mk-lane-row">
                    {row.map((t) => (
                      <button type="button" key={t.id} onClick={() => onPick(t.id)}
                        className={`mk-block-${t.kind} ${t.decision ? `is-${t.decision}` : ""}`}
                        style={{ gridColumn: `${t.from + 1} / ${t.to + 1}` }}
                        aria-label={`${t.kind === "buy" ? "Buy" : "Sell"} ${kw(t.kw)}, ${clock(t.from)} to ${clock(t.to)}. Show the suggestion.`}
                        title={`${t.kind === "buy" ? "Buy" : "Sell"} ${kw(t.kw)}, ${clock(t.from)}–${clock(t.to)}`}>
                        {t.kind === "buy" ? "Buy" : "Sell"}
                      </button>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="mk-lane">
            <span className="mk-lane-name">Grid</span>
            <div className="mk-heat" role="img"
              aria-label={`The whole grid is busiest in the hours starting ${data.grid.busy.map(clock).join(", ")}.`}>
              {total.map((v, h) => (
                <i key={h} title={`${clock(h)}: all companies together ${kw(v)}`}
                  style={{ background: `color-mix(in srgb, var(--primary) ${Math.round((v / highest) ** 2 * 100)}%, var(--secondary))` }} />
              ))}
            </div>
          </div>
          <p className="small mk-note">
            The grid strip is darker the more all companies draw together. In its busiest hour, {clock(total.indexOf(highest))},
            they need {kw(highest)}; their power limits add up to {num(data.grid.capacity)} kW.
          </p>
        </>
      )}
    </section>
  );
}
