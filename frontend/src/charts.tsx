/**
 * Hand-drawn SVG and HTML charts. One axis each, thin marks, a legend when there are two or more
 * series, values on hover or with the arrow keys, and a table view of every chart.
 */
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Button } from "./components/ui/button";
import { clock, day, kw, longDay, month as monthName, num } from "./format";

export interface Series {
  name: string;
  values: (number | null)[];
  color: string;
  dashed?: boolean;
  /** Drawn as a flat step per column, as limits are. */
  step?: boolean;
}

const PAD = { left: 46, right: 10, top: 18, bottom: 24 };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => entry.contentRect.width && setWidth(Math.max(240, entry.contentRect.width)));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

/** Round axis ticks from zero (or below) up to at least `high`. */
export function ticks(low: number, high: number): number[] {
  const raw = (high - low || 1) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw)!;
  const out: number[] = [];
  for (let v = Math.floor(low / step) * step; v < high + step * 0.999; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

/** Which column or point the pointer or the arrow keys are on. */
export function useCursor(count: number) {
  const [index, setIndex] = useState<number | null>(null);
  const clamp = (i: number) => Math.max(0, Math.min(count - 1, i));
  return {
    index: index != null && index < count ? index : null,
    set: (i: number | null) => setIndex(i == null ? null : clamp(i)),
    onKeyDown: (e: KeyboardEvent) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      setIndex((i) => clamp((i ?? (e.key === "ArrowRight" ? -1 : count)) + (e.key === "ArrowRight" ? 1 : -1)));
    },
  };
}

function Head({ title, subtitle, table, onToggle, right }: {
  title?: string;
  subtitle?: ReactNode;
  table: boolean;
  onToggle: () => void;
  right?: ReactNode;
}) {
  return (
    <div className="panel-head">
      <div>
        {title && <h2>{title}</h2>}
        {subtitle && <div className="small">{subtitle}</div>}
      </div>
      <div className="row">
        {right}
        <Button variant="link" size="inline" className="no-print small" onClick={onToggle}>
          {table ? "Show chart" : "Show as table"}
        </Button>
      </div>
    </div>
  );
}

export function Legend({ items }: { items: { name: string; color?: string; shape?: "square" | "line" | "dash" }[] }) {
  return (
    <div className="legend">
      {items.map((item) => (
        <span key={item.name}>
          <i className={`swatch ${item.shape && item.shape !== "square" ? item.shape : ""}`}
            style={item.shape === "dash" ? undefined : { background: item.color }} />
          {item.name}
        </span>
      ))}
    </div>
  );
}

/* ---------------------------------------------------------------------------------------------
 * The ceiling: the highest hour of every day in one month, against a power limit.
 * ------------------------------------------------------------------------------------------- */

export function DayBars({ days, month, cap, capName, title, subtitle, controls }: {
  days: { date: string; time: string; kw: number }[];
  /** "2026-01" */
  month: string;
  /** The line the bars are held against; null draws no line. */
  cap: number | null;
  capName: string;
  title: string;
  subtitle?: ReactNode;
  controls?: ReactNode;
}) {
  const [table, setTable] = useState(false);
  const inMonth = days.filter((d) => d.date.startsWith(month));
  const byNumber = new Map(inMonth.map((d) => [Number(d.date.slice(8)), d]));
  const first = Math.min(...byNumber.keys());
  const last = Math.max(...byNumber.keys());
  // every calendar day gets a place, so days the fee does not count show as gaps
  const slots = inMonth.length ? Array.from({ length: last - first + 1 }, (_, i) => first + i) : [];
  const scale = ticks(0, Math.max(1, cap ?? 0, ...inMonth.map((d) => d.kw)) * 1.12);
  const top = scale[scale.length - 1];
  const pct = (v: number) => `${(v / top) * 100}%`;
  const cursor = useCursor(slots.length);
  const hovered = cursor.index == null ? null : byNumber.get(slots[cursor.index]) ?? null;
  const gaps = slots.length > inMonth.length;
  const over = inMonth.filter((d) => cap != null && d.kw > cap).length;

  return (
    <div className="stack tight">
      <Head title={title} subtitle={subtitle} table={table} onToggle={() => setTable(!table)} right={controls} />
      {cap != null && !table && (
        <Legend items={[
          { name: "Up to the line", color: "var(--baseline)" },
          { name: "Above the line", color: "var(--excess)" },
          { name: capName, shape: "dash" },
        ]} />
      )}
      {table ? (
        <div className="tbl-wrap">
          <table className="tbl">
            <thead>
              <tr><th>Day</th><th>Hour</th><th className="num">Highest hour</th>{cap != null && <th className="num">Above the line</th>}</tr>
            </thead>
            <tbody>
              {inMonth.map((d) => (
                <tr key={d.date}>
                  <td>{day(d.date)}</td><td>{d.time.slice(11, 16)}</td><td className="num">{kw(d.kw)}</td>
                  {cap != null && <td className="num">{d.kw > cap ? kw(d.kw - cap) : "–"}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div>
          <div className="ceiling" style={{ marginTop: 22 }}>
            <div className="ceiling-plot" tabIndex={0} role="img"
              aria-label={`${title}. ${inMonth.length} days${cap != null ? `, ${over} of them above ${kw(cap)}` : ""}. Use the arrow keys to read each day.`}
              onKeyDown={cursor.onKeyDown} onPointerLeave={() => cursor.set(null)} onBlur={() => cursor.set(null)}>
              {scale.map((v) => (
                <div key={v} className="ceiling-grid" style={{ bottom: pct(v) }}><span>{num(v)}</span></div>
              ))}
              {slots.map((n, i) => {
                const d = byNumber.get(n);
                const above = d && cap != null ? Math.max(0, d.kw - cap) : 0;
                return (
                  <div key={n} className={`ceiling-day ${cursor.index === i ? "is-on" : ""}`} onPointerEnter={() => cursor.set(i)}>
                    {d && above > 0 && <i className="over" style={{ height: pct(above) }} />}
                    {d && <i className="under" style={{ height: pct(d.kw - above) }} />}
                  </div>
                );
              })}
              {cap != null && (
                <div className="ceiling-line" style={{ bottom: pct(cap) }}><span>{kw(cap)}</span></div>
              )}
              {hovered && (
                <div className="tooltip" style={cursor.index! > slots.length / 2
                  ? { right: `${100 - (cursor.index! / slots.length) * 100 + 1}%` }
                  : { left: `${((cursor.index! + 1) / slots.length) * 100 + 1}%` }}>
                  <div>{longDay(hovered.date)}</div>
                  <div className="strong">{kw(hovered.kw)} at {hovered.time.slice(11, 16)}</div>
                  {cap != null && hovered.kw > cap && <div>{kw(hovered.kw - cap)} above the line</div>}
                </div>
              )}
            </div>
            <div className="ceiling-ticks" aria-hidden="true">
              {slots.map((n, i) => <span key={n}>{i % 7 === 0 ? `${n} ${monthName(month).slice(0, 3)}` : ""}</span>)}
            </div>
          </div>
          <div className="small" style={{ marginTop: 6 }}>
            kW, highest hour of each day.{gaps && " Empty places are days the power fee does not count, or days without readings."}
          </div>
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------------------------------------
 * Line and column charts
 * ------------------------------------------------------------------------------------------- */

export function Chart({ title, subtitle, x, xName, series, kind, height = 220, tip }: {
  title?: string;
  subtitle?: ReactNode;
  x: string[];
  xName: string;
  series: Series[];
  kind: "line" | "column";
  height?: number;
  /** Longer names for the tooltip and table than the axis has room for. */
  tip?: string[];
}) {
  const [table, setTable] = useState(false);
  const names = tip ?? x;
  return (
    <div className="stack tight">
      <Head title={title} subtitle={subtitle} table={table} onToggle={() => setTable(!table)} />
      {series.length > 1 && !table && (
        <Legend items={series.map((s) => ({ name: s.name, color: s.color, shape: s.dashed ? "dash" : "line" }))} />
      )}
      {table ? (
        <div className="tbl-wrap">
          <table className="tbl">
            <thead>
              <tr><th>{xName}</th>{series.map((s) => <th key={s.name} className="num">{s.name} (kW)</th>)}</tr>
            </thead>
            <tbody>
              {names.map((label, row) => (
                <tr key={row}><td>{label}</td>{series.map((s) => <td key={s.name} className="num">{num(s.values[row])}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Plot x={x} names={names} series={series} kind={kind} height={height} />
      )}
    </div>
  );
}

function Plot({ x, names, series, kind, height }: { x: string[]; names: string[]; series: Series[]; kind: "line" | "column"; height: number }) {
  const [ref, width] = useWidth();
  const all = series.flatMap((s) => s.values).filter((v): v is number => v != null);
  const scale = ticks(Math.min(0, ...all), Math.max(1, ...all));
  const [low, high] = [scale[0], scale[scale.length - 1]];
  const inner = width - PAD.left - PAD.right;
  const band = inner / x.length;
  // steps need every column to have a width, like a column chart
  const banded = kind === "column" || series.some((s) => s.step);
  const at = (i: number) => (banded ? PAD.left + band * (i + 0.5) : PAD.left + (i / Math.max(1, x.length - 1)) * inner);
  const y = (v: number) => PAD.top + (1 - (v - low) / (high - low)) * (height - PAD.top - PAD.bottom);
  const cursor = useCursor(x.length);
  const index = cursor.index;
  const every = Math.max(1, Math.ceil(x.length / Math.max(2, Math.floor(width / 58))));
  const thickness = Math.max(3, Math.min(30, band * 0.65));

  const path = (s: Series) =>
    s.values
      .map((v, i) => {
        if (v == null) return "";
        const start = i === 0 || s.values[i - 1] == null;
        if (s.step) return `${start ? "M" : "L"}${(at(i) - band / 2).toFixed(1)},${y(v).toFixed(1)}H${(at(i) + band / 2).toFixed(1)}`;
        return `${start ? "M" : "L"}${at(i).toFixed(1)},${y(v).toFixed(1)}`;
      })
      .join("");

  let marks: ReactNode;
  if (kind === "column") {
    marks = series[0].values.map((v, i) => {
      if (v == null || v <= 0) return null;
      const [left, top, base] = [at(i) - thickness / 2, y(v), y(0)];
      const r = Math.min(4, thickness / 2, base - top);
      return (
        <path key={i} fill={series[0].color} opacity={index == null || index === i ? 1 : 0.65}
          d={`M${left},${base}V${top + r}Q${left},${top} ${left + r},${top}H${left + thickness - r}Q${left + thickness},${top} ${left + thickness},${top + r}V${base}Z`} />
      );
    });
  } else {
    marks = series.map((s) => (
      <path key={s.name} d={path(s)} fill="none" stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined}
        strokeLinejoin="round" strokeLinecap={s.dashed ? "butt" : "round"} />
    ));
  }

  return (
    <div className="chart" ref={ref}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" tabIndex={0}
        aria-label={`${series.map((s) => s.name).join(", ")} in kW. Use the arrow keys to read the values.`}
        onKeyDown={cursor.onKeyDown} onBlur={() => cursor.set(null)} onPointerLeave={() => cursor.set(null)}
        onPointerMove={(e) => {
          const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
          cursor.set(banded ? Math.floor((px - PAD.left) / band) : Math.round(((px - PAD.left) / inner) * (x.length - 1)));
        }}>
        {scale.map((v) => (
          <g key={v}>
            <line className={v === 0 ? "baseline" : "gridline"} x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} />
            <text x={PAD.left - 8} y={y(v) + 4} textAnchor="end">{num(v)}</text>
          </g>
        ))}
        <text x={0} y={10}>kW</text>
        {x.map((label, i) => (i % every === 0 ? <text key={i} x={at(i)} y={height - 6} textAnchor="middle">{label}</text> : null))}
        {index != null && kind === "line" && <line className="cursor" x1={at(index)} x2={at(index)} y1={PAD.top} y2={height - PAD.bottom} />}
        {marks}
        {index != null && kind === "line" && series.map((s) =>
          s.values[index] == null || s.dashed || s.step ? null : (
            <circle key={s.name} cx={at(index)} cy={y(s.values[index]!)} r={4.5} fill={s.color} stroke="var(--card)" strokeWidth={2} />
          ),
        )}
      </svg>
      {index != null && (
        <div className="tooltip" style={at(index) > width * 0.55 ? { right: width - at(index) + 12 } : { left: at(index) + 12 }}>
          <div>{names[index]}</div>
          {series.map((s) => (
            <div key={s.name} className="row" style={{ gap: 8 }}>
              <i className="swatch line" style={{ background: s.color }} />
              <strong>{kw(s.values[index])}</strong>
              <span>{s.name}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------------------------------------
 * Mean power per weekday and hour
 * ------------------------------------------------------------------------------------------- */

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function Heatmap({ rows }: { rows: (number | null)[][] }) {
  const [table, setTable] = useState(false);
  const high = Math.max(1, ...rows.flat().map((v) => v ?? 0));
  return (
    <div className="stack tight">
      <Head title="When in the week do you use the most?" subtitle="Average power for each weekday and hour. Darker means more."
        table={table} onToggle={() => setTable(!table)} />
      {table ? (
        <div className="tbl-wrap">
          <table className="tbl">
            <thead><tr><th>Hour</th>{DAYS.map((d) => <th key={d} className="num">{d} (kW)</th>)}</tr></thead>
            <tbody>
              {rows[0].map((_, h) => (
                <tr key={h}><td>{clock(h)}</td>{rows.map((r, d) => <td key={d} className="num">{num(r[h])}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div>
          <div className="heatmap">
            {rows.map((values, d) => (
              <div className="heat-row" key={d}>
                <span>{DAYS[d]}</span>
                {values.map((v, h) => (
                  <i key={h} title={`${DAYS[d]} at ${clock(h)}: ${kw(v)}`}
                    style={{ background: `color-mix(in srgb, var(--primary) ${Math.round(((v ?? 0) / high) * 100)}%, var(--secondary))` }} />
                ))}
              </div>
            ))}
            <div className="heat-row">
              <span />
              {rows[0].map((_, h) => <b key={h}>{h % 4 === 0 ? String(h).padStart(2, "0") : ""}</b>)}
            </div>
          </div>
          <div className="heat-scale small">0 kW <i /> {kw(high)}</div>
        </div>
      )}
    </div>
  );
}
