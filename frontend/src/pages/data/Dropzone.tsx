import { UploadCloud } from "lucide-react";
import { useState } from "react";
import { api, type State } from "../../api";
import type { Run } from "../../App";

interface Props {
  run: Run;
  busy: boolean;
  compact?: boolean;
  /** Runs first, for example to save what has been typed. */
  before?: () => Promise<unknown>;
}

export default function Dropzone({ run, busy, compact, before }: Props) {
  const [over, setOver] = useState(false);

  /** One at a time, so that one bad file does not stop the others. */
  const upload = (list: FileList | null) => {
    const files = Array.from(list ?? []);
    if (!files.length) return;
    run(async () => {
      await before?.();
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
    }, files.length > 1 ? `Reading ${files.length} files…` : `Reading ${files[0].name}…`);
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
      <UploadCloud aria-hidden="true" />
      <strong>{compact ? "Add more files" : "Drop your files here, or click to choose"}</strong>
      <span className="small">Meter files, invoices, lists, schedules, photos or a zip. Several files are fine.</span>
      <input type="file" multiple disabled={busy}
        onChange={(e) => {
          upload(e.target.files);
          e.target.value = "";
        }} />
    </label>
  );
}
