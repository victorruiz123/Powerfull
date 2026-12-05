import { FileQuestion, FileText, Gauge, Trash2 } from "lucide-react";
import { api, type FileInfo, type Role, type State } from "../../api";
import type { Run } from "../../App";
import { Button } from "../../components/ui/button";
import { day, num } from "../../format";
import Dropzone from "./Dropzone";

const TYPES: Record<string, string> = {
  invoice: "Invoice",
  contract: "Contract",
  equipment_list: "Equipment list",
  schedule: "Schedule",
  energy_report: "Energy report",
  company_other: "Document about you",
  general: "General material",
};

function describe(file: FileInfo): string {
  const stats = file.reading?.stats;
  if (file.kind === "measurement") {
    if (file.reading!.questions.length || !stats) return "Meter data that needs more information (see below)";
    return `Meter data: ${num(stats.rows)} values, ${day(stats.start)} to ${day(stats.end)}, every ${stats.interval_minutes} minutes`;
  }
  if (file.kind === "unreadable") return file.note;
  if (file.document) {
    const { type, about_company, summary, facts } = file.document;
    const found = !about_company || !facts ? "no facts about you taken from it" : facts === 1 ? "1 fact taken from it" : `${facts} facts taken from it`;
    return `${TYPES[type] ?? "Document"}: ${summary} (${found})`;
  }
  const note = file.note.replace(/\.$/, "");
  return file.unread ? `${note}. Not read by AI yet.` : `${note}.`;
}

export default function FileList({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const files = state.data!.files;
  const several = files.filter((f) => f.kind === "measurement").length > 1;

  return (
    <section className="panel">
      <h2>Your files ({files.length})</h2>
      <ul className="files">
        {files.map((file) => {
          const Icon = file.kind === "measurement" ? Gauge : file.kind === "unreadable" ? FileQuestion : FileText;
          return (
            <li key={file.id}>
              <Icon aria-hidden="true" />
              <div className="grow">
                <div className="file-name">{file.name}{file.origin && <span className="small"> (from {file.origin})</span>}</div>
                <div className="small">{describe(file)}</div>
                {file.kind === "measurement" && several && (
                  <label className="role">
                    <span className="small">Used as</span>
                    <select value={file.role === "main" || file.role === "part" || file.role === "off" ? file.role : ""}
                      disabled={busy} aria-invalid={file.role === "ask"}
                      onChange={(e) => run(() => api.mapping(file.id, { role: e.target.value as Role }), "Recalculating…")}>
                      {(file.role === "ask" || file.role === "pending") && <option value="" disabled>Choose…</option>}
                      <option value="main">The whole site</option>
                      <option value="part">Own meter on one part</option>
                      <option value="off">Not used</option>
                    </select>
                    <span className="small">{file.role_why}</span>
                  </label>
                )}
              </div>
              <Button variant="ghost" size="icon" disabled={busy} aria-label={`Remove ${file.name}`} title="Remove"
                onClick={() => run(() => api.remove(file.id), "Removing…")}>
                <Trash2 />
              </Button>
            </li>
          );
        })}
      </ul>
      <Dropzone run={run} busy={busy} compact />
    </section>
  );
}
