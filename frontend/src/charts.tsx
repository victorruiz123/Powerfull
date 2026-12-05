import { type ReactNode, useEffect, useRef, useState } from "react";
import { num } from "./format";

export interface Series {
  name: string;
  values: (number | null)[];
}

const COLORS = ["var(--s1)", "var(--s2)"];
const PAD = { left: 46, right: 12, top: 16, bottom: 22 };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(240, entry.contentRect.width)));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

/** Round axis ticks from zero (or below) up to at least `high`. */
function ticks(low: number, high: number): number[] {
  const raw = (high - low || 1) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw)!;
  const out: number[] = [];
  for (let v = Math.floor(low / step) * step; v < high + step * 0.999; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

function useHover(count: number, toIndex: (px: number) => number) {
  const [index, setIndex] = useState<number | null>(null);
  const clamp = (i: number) => Math.max(0, Math.min(count - 1, i));
  return {
    index: index != null && index < count ? index : null,
    handlers: {
      tabIndex: 0,
      onPointerMove: (e: React.PointerEvent<SVGSVGElement>) =>
        setIndex(clamp(toIndex(e.clientX - e.currentTarget.getBoundingClientRect().left))),
      onPointerLeave: () => setIndex(null),
      onBlur: () => setIndex(null),
      onKeyDown: (e: React.KeyboardEvent) => {
        if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
        e.preventDefault();
        setIndex((i) => clamp((i ?? 0) + (e.key === "ArrowRight" ? 1 : -1)));
      },
    },
  };
}

interface Props {
  title: string;
  subtitle?: string;
  x: string[];
  xName: string;
  series: Series[];
  kind: "line" | "column";
}

export function Chart({ title, subtitle, x, xName, series, kind }: Props) {
  const [table, setTable] = useState(false);
  return (
    <section className="card">
      <div className="spread">
        <div>
          <h2>{title}</h2>
          {subtitle && <div className="small">{subtitle}</div>}
        </div>
        <button className="link small" onClick={() => setTable(!table)}>{table ? "Visa diagram" : "Visa tabell"}</button>
      </div>
      {series.length > 1 && !table && (
        <div className="legend">
          {series.map((s, i) => (
            <span key={s.name}><i style={{ background: COLORS[i] }} />{s.name}</span>
          ))}
        </div>
      )}
      {table ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>{xName}</th>{series.map((s) => <th key={s.name} className="n">{s.name} (kW)</th>)}</tr>
            </thead>
            <tbody>
              {x.map((label, row) => (
                <tr key={row}><td>{label}</td>{series.map((s) => <td key={s.name} className="n">{num(s.values[row])}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Plot x={x} series={series} kind={kind} />
      )}
    </section>
  );
}

function Plot({ x, series, kind }: { x: string[]; series: Series[]; kind: "line" | "column" }) {
  const [ref, width] = useWidth();
  const height = 200;
  const all = series.flatMap((s) => s.values).filter((v): v is number => v != null);
  const scale = ticks(Math.min(0, ...all), Math.max(1, ...all));
  const [low, high] = [scale[0], scale[scale.length - 1]];
  const inner = width - PAD.left - PAD.right;
  const band = inner / x.length;
  const at = (i: number) => (kind === "column" ? PAD.left + band * (i + 0.5) : PAD.left + (i / Math.max(1, x.length - 1)) * inner);
  const y = (v: number) => PAD.top + (1 - (v - low) / (high - low)) * (height - PAD.top - PAD.bottom);
  const { index, handlers } = useHover(x.length, (px) =>
    kind === "column" ? Math.floor((px - PAD.left) / band) : Math.round(((px - PAD.left) / inner) * (x.length - 1)),
  );
  const every = Math.max(1, Math.ceil(x.length / Math.max(2, Math.floor(width / 56))));
  const thickness = Math.max(2, Math.min(28, band * 0.65));

  const path = (values: (number | null)[]) =>
    values
      .map((v, i) => (v == null ? "" : `${i === 0 || values[i - 1] == null ? "M" : "L"}${at(i).toFixed(1)},${y(v).toFixed(1)}`))
      .join("");

  let marks: ReactNode;
  if (kind === "column") {
    marks = series[0].values.map((v, i) => {
      if (v == null || v <= 0) return null;
      const [left, top, base] = [at(i) - thickness / 2, y(v), y(0)];
      const r = Math.min(4, thickness / 2, base - top);
      return (
        <path key={i} fill={COLORS[0]}
          d={`M${left},${base}V${top + r}Q${left},${top} ${left + r},${top}H${left + thickness - r}Q${left + thickness},${top} ${left + thickness},${top + r}V${base}Z`} />
      );
    });
  } else {
    marks = series.map((s, i) => (
      <path key={s.name} d={path(s.values)} fill="none" stroke={COLORS[i]} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
    ));
  }

  return (
    <div className="chart" ref={ref}>
      <svg width={width} height={height} role="img" aria-label={`${series.map((s) => s.name).join(", ")} i kW`} {...handlers}>
        {scale.map((v) => (
          <g key={v}>
            <line className={v === 0 ? "baseline" : "gridline"} x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} />
            <text x={PAD.left - 6} y={y(v) + 4} textAnchor="end">{num(v)}</text>
          </g>
        ))}
        <text x={0} y={9}>kW</text>
        {x.map((label, i) => (i % every === 0 ? <text key={i} x={at(i)} y={height - 6} textAnchor="middle">{label}</text> : null))}
        {index != null && kind === "line" && <line className="cursor" x1={at(index)} x2={at(index)} y1={PAD.top} y2={height - PAD.bottom} />}
        {marks}
        {index != null && kind === "line" && series.map((s, i) =>
          s.values[index] == null ? null : (
            <circle key={s.name} cx={at(index)} cy={y(s.values[index]!)} r={4} fill={COLORS[i]} stroke="var(--surface)" strokeWidth={2} />
          ),
        )}
      </svg>
      {index != null && (
        <div className="tooltip" style={at(index) > width * 0.6 ? { right: width - at(index) + 10 } : { left: at(index) + 10 }}>
          <div className="small">{x[index]}</div>
          {series.map((s, i) => (
            <div key={s.name}><i style={{ background: COLORS[i] }} /><strong>{num(s.values[index])} kW</strong> <span className="small">{s.name}</span></div>
          ))}
        </div>
      )}
    </div>
  );
}
