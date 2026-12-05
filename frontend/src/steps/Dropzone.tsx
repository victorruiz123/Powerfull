import { useState } from "react";
import { api, type State } from "../api";
import type { Run } from "../App";

export default function Dropzone({ run, busy, compact }: { run: Run; busy: boolean; compact?: boolean }) {
  const [over, setOver] = useState(false);

  /** One at a time, so that one bad file does not stop the others. */
  const upload = (list: FileList | null) => {
    const files = Array.from(list ?? []);
    if (!files.length) return;
    run(async () => {
      let state: State | null = null;
      const failed: string[] = [];
      const problems: string[] = [];
      for (const file of files) {
        try {
          state = await api.upload(file);
          problems.push(...state.problems);
        } catch (e) {
          failed.push(`${file.name}: ${(e as Error).message}`);
        }
      }
      state ??= await api.state();
      return { ...state, problems: [...problems, ...failed] };
    }, files.length > 1 ? `Läser ${files.length} filer…` : `Läser ${files[0].name}…`);
  };

  return (
    <label
      className={`dropzone${over ? " over" : ""}${compact ? " compact" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        if (!busy) upload(e.dataTransfer.files);
      }}
    >
      <strong>{compact ? "Lägg till fler filer" : "Dra hit era filer, eller klicka för att välja"}</strong>
      <span className="small">Mätfiler, fakturor, listor, scheman, bilder eller en zip. Flera filer går bra.</span>
      <input type="file" multiple disabled={busy}
        onChange={(e) => {
          upload(e.target.files);
          e.target.value = "";
        }} />
    </label>
  );
}
