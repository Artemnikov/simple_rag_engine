"use client";
import { useState } from "react";
import { api } from "@/lib/api";

type Props = { onIngested: (jobIds: string[], docIds: string[]) => void };

export function UrlIngestForm({ onIngested }: Props) {
  const [url, setUrl] = useState("");
  const [depth, setDepth] = useState(0);
  const [sameDomain, setSameDomain] = useState(true);
  const [maxPages, setMaxPages] = useState(50);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!url.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.ingestUrl({ url, crawl_depth: depth, same_domain: sameDomain, max_pages: maxPages });
      const docIds = r.document_ids ?? (r.document_id ? [r.document_id] : []);
      const jobIds = r.job_ids ?? (r.job_id ? [r.job_id] : []);
      onIngested(jobIds, docIds);
      setUrl("");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="rounded-lg border border-border bg-panel p-4 space-y-3">
      <input
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        placeholder="https://example.com/article"
        className="w-full bg-bg border border-border rounded px-3 py-2 text-sm"
      />
      <div className="flex items-center gap-4 text-xs text-muted">
        <label className="flex items-center gap-2">
          Depth
          <input
            type="number" min={0} max={5}
            value={depth}
            onChange={(e) => setDepth(parseInt(e.target.value, 10) || 0)}
            className="w-14 bg-bg border border-border rounded px-2 py-1"
          />
        </label>
        <label className="flex items-center gap-2">
          Max pages
          <input
            type="number" min={1} max={1000}
            value={maxPages}
            onChange={(e) => setMaxPages(parseInt(e.target.value, 10) || 50)}
            className="w-20 bg-bg border border-border rounded px-2 py-1"
          />
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={sameDomain} onChange={(e) => setSameDomain(e.target.checked)} />
          Same domain only
        </label>
      </div>
      <button type="submit" disabled={busy} className="px-3 py-1.5 rounded bg-accent/20 hover:bg-accent/30 text-sm">
        {busy ? "Queueing…" : depth > 0 ? "Crawl & index" : "Fetch & index"}
      </button>
      {error && <p className="text-xs text-red-400">{error}</p>}
    </form>
  );
}
