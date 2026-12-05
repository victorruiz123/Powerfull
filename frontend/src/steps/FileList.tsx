import { api, type FileInfo, type Role, type State } from "../api";
import type { Run } from "../App";
import { day, num } from "../format";

const TYPES: Record<string, string> = {
  invoice: "Faktura",
  contract: "Avtal",
  equipment_list: "Utrustningslista",
  schedule: "Schema",
  energy_report: "Energirapport",
  company_other: "Dokument om er",
  general: "Allmänt underlag",
};

function describe(file: FileInfo): string {
  const stats = file.reading?.stats;
  if (file.kind === "measurement") {
    if (file.reading!.questions.length || !stats) return "Mätdata som behöver kompletteras (se nedan)";
    return `Mätdata: ${num(stats.rows)} värden, ${day(stats.start)} – ${day(stats.end)}, ${stats.interval_minutes} min`;
  }
  if (file.kind === "unreadable") return file.note;
  if (file.document) {
    const { type, about_company, summary, facts } = file.document;
    const found = !about_company || !facts ? "inga uppgifter om er hämtade" : facts === 1 ? "1 uppgift hämtad" : `${facts} uppgifter hämtade`;
    return `${TYPES[type] ?? "Dokument"}: ${summary} (${found})`;
  }
  const note = file.note.replace(/\.$/, "");
  return file.unread ? `${note}. Inte läst av AI ännu.` : `${note}.`;
}

export default function FileList({ state, run, busy }: { state: State; run: Run; busy: boolean }) {
  const files = state.data!.files;
  const several = files.filter((f) => f.kind === "measurement").length > 1;

  return (
    <section className="card">
      <h2>Era filer ({files.length})</h2>
      <ul className="files">
        {files.map((file) => (
          <li key={file.id} className={file.kind === "unreadable" ? "muted" : ""}>
            <div className="grow">
              <div className="file-name">{file.name}{file.origin && <span className="small"> · ur {file.origin}</span>}</div>
              <div className="small">{describe(file)}</div>
              {file.kind === "measurement" && several && (
                <label className="role">
                  <span className="small">Används som</span>
                  <select value={file.role === "main" || file.role === "part" || file.role === "off" ? file.role : ""}
                    disabled={busy} aria-invalid={file.role === "ask"}
                    onChange={(e) => run(() => api.mapping(file.id, { role: e.target.value as Role }), "Räknar om…")}>
                    {(file.role === "ask" || file.role === "pending") && <option value="" disabled>Välj…</option>}
                    <option value="main">Hela anläggningen</option>
                    <option value="part">Egen mätare på en del</option>
                    <option value="off">Används inte</option>
                  </select>
                  <span className="small">{file.role_why}</span>
                </label>
              )}
            </div>
            <button className="link" disabled={busy} aria-label={`Ta bort ${file.name}`}
              onClick={() => run(() => api.remove(file.id), "Tar bort…")}>
              Ta bort
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
