"use client";
import { useState } from "react";
import { api } from "@/lib/api";

type Props = { onIngested: (jobId: string, docId: string) => void };

export function UploadZone({ onIngested }: Props) {
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      for (const f of Array.from(files)) {
        const r = await api.ingestFile(f);
        onIngested(r.job_id, r.document_id);
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => { e.preventDefault(); setDrag(false); handleFiles(e.dataTransfer.files); }}
      className={`rounded-lg border-2 border-dashed p-10 text-center transition
        ${drag ? "border-accent bg-bg" : "border-border bg-panel"}`}
    >
      <p className="text-sm text-muted">Drop files here, or</p>
      <label className="inline-block mt-2 px-3 py-1.5 rounded bg-accent/20 text-ink cursor-pointer hover:bg-accent/30">
        choose files
        <input type="file" multiple className="hidden" onChange={(e) => handleFiles(e.target.files)} />
      </label>
      <p className="text-xs text-muted mt-3">PDF, Office, MD/HTML, images, audio/video</p>
      {busy && <p className="mt-3 text-xs text-accent">Uploading…</p>}
      {error && <p className="mt-3 text-xs text-red-400">{error}</p>}
    </div>
  );
}
