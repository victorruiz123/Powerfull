/** A day as 24 columns, with an optional limit drawn as the dashed "ceiling" line. */
import type { ReactNode } from "react";
import { ticks, useCursor } from "../charts";
import { clock, num } from "../format";

export interface Part {
  value: number;
  /** CSS class: its colour. Parts are given from the bottom up. */
  tone: "under" | "over" | "others" | "you";
}

export default function HourBars({ columns, limit, marks, tip, label, height = 220 }: {
  columns: Part[][];
  limit?: { value: number; text: string };
  /** A second figure per hour, drawn as a short green line (the day with the actions). */
  marks?: (number | null)[] | null;
  tip: (hour: number) => ReactNode;
  label: string;
  height?: number;
}) {
  const cursor = useCursor(24);
  const tallest = Math.max(1, limit?.value ?? 0, ...columns.map((parts) => parts.reduce((sum, p) => sum + p.value, 0)));
  const scale = ticks(0, tallest * 1.08);
  const top = scale[scale.length - 1];
  const pct = (v: number) => `${(Math.max(0, v) / top) * 100}%`;
  const at = cursor.index;

  return (
    <div className="hours">
      <div className="hours-plot" style={{ height }} tabIndex={0} role="img"
        aria-label={`${label} Use the arrow keys to read each hour.`}
        onKeyDown={cursor.onKeyDown} onPointerLeave={() => cursor.set(null)} onBlur={() => cursor.set(null)}>
        {scale.map((v) => <div key={v} className="hours-rule" style={{ bottom: pct(v) }}><span>{num(v)}</span></div>)}
        {columns.map((parts, hour) => (
          <div key={hour} className={`hours-col ${at === hour ? "is-on" : ""}`} onPointerEnter={() => cursor.set(hour)}>
            {[...parts].reverse().filter((p) => p.value > 0).map((p) => (
              <i key={p.tone} className={`part-${p.tone}`} style={{ height: pct(p.value) }} />
            ))}
            {marks?.[hour] != null && <b className="hours-mark" style={{ bottom: pct(marks[hour]!) }} />}
          </div>
        ))}
        {limit && <div className="hours-limit" style={{ bottom: pct(limit.value) }}><span>{limit.text}</span></div>}
        {at != null && (
          <div className="tooltip" style={at > 12 ? { right: `${100 - (at / 24) * 100 + 1}%` } : { left: `${((at + 1) / 24) * 100 + 1}%` }}>
            <div className="strong">{clock(at)}–{clock(at + 1)}</div>
            {tip(at)}
          </div>
        )}
      </div>
      <div className="hours-ticks" aria-hidden="true">
        {columns.map((_, h) => <span key={h}>{h % 3 === 0 ? String(h).padStart(2, "0") : ""}</span>)}
      </div>
    </div>
  );
}
