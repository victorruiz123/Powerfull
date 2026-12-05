/** Small building blocks used on several pages. */
import { AlertTriangle, ChevronRight, CircleAlert, Info } from "lucide-react";
import type { ReactNode } from "react";

export function Notice({ tone = "info", children, role }: { tone?: "info" | "warn" | "bad" | "good"; children: ReactNode; role?: string }) {
  const Icon = tone === "bad" ? CircleAlert : tone === "warn" ? AlertTriangle : Info;
  return (
    <div className={`notice ${tone === "info" ? "" : tone}`} role={role}>
      <Icon aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function Disclosure({ summary, hint, children, open, className = "" }: {
  summary: ReactNode;
  hint?: ReactNode;
  children: ReactNode;
  open?: boolean;
  className?: string;
}) {
  return (
    <details className={`disclosure ${className}`} open={open}>
      <summary>
        <ChevronRight aria-hidden="true" />
        <span>
          {summary}
          {hint && <span className="small"> {hint}</span>}
        </span>
      </summary>
      <div className="disclosure-body">{children}</div>
    </details>
  );
}

const TAGS = {
  measured: "Measured",
  forecast: "Forecast",
  assumption: "Assumption",
  simulated: "Simulated",
  invented: "Invented example",
};

/** Says where a figure comes from. */
export function Tag({ kind, children }: { kind: keyof typeof TAGS | "good" | "bad" | "plain"; children?: ReactNode }) {
  return <span className={`tag ${kind}`}>{children ?? TAGS[kind as keyof typeof TAGS]}</span>;
}

export function Segmented<T extends string | number>({ label, options, value, onChange }: {
  label: string;
  options: [T, string][];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map(([key, text]) => (
        <button type="button" key={key} aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>
      ))}
    </div>
  );
}
