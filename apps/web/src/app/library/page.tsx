"use client";
import { useEffect, useState } from "react";
import { Trash2, ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import type { DocumentRow } from "@/lib/types";

export default function LibraryPage() {
  const [docs, setDocs] = useState<DocumentRow[]>([]);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    try { setDocs(await api.listDocuments()); } finally { setLoading(false); }
  }

  useEffect(() => { void refresh(); }, []);

  async function remove(id: string) {
    if (!confirm("Delete document and all its chunks?")) return;
    await api.deleteDocument(id);
    setDocs((d) => d.filter((x) => x.id !== id));
  }

  return (
    <div className="max-w-5xl mx-auto p-8 space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Library</h1>
        <button onClick={refresh} className="text-xs text-muted hover:text-ink">refresh</button>
      </div>
      {loading ? (
        <p className="text-sm text-muted">Loading…</p>
      ) : docs.length === 0 ? (
        <p className="text-sm text-muted">No documents yet. Add some from <a className="text-accent" href="/sources">Sources</a>.</p>
      ) : (
        <div className="rounded-lg border border-border bg-panel overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-bg/40 text-xs text-muted">
              <tr>
                <th className="text-left p-3">Title</th>
                <th className="text-left p-3 w-24">Type</th>
                <th className="text-left p-3 w-16">Lang</th>
                <th className="text-left p-3 w-24">Status</th>
                <th className="p-3 w-24"></th>
              </tr>
            </thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.id} className="border-t border-border">
                  <td className="p-3">
                    <div className="font-medium">{d.title}</div>
                    {d.error && <div className="text-xs text-red-400">{d.error}</div>}
                  </td>
                  <td className="p-3 text-xs text-muted">{d.source_type}</td>
                  <td className="p-3 text-xs text-muted">{d.lang ?? "—"}</td>
                  <td className="p-3 text-xs">
                    <span className={
                      d.status === "ready" ? "text-emerald-400" :
                      d.status === "failed" ? "text-red-400" : "text-muted"
                    }>{d.status}</span>
                  </td>
                  <td className="p-3 text-right">
                    <a
                      href={api.originalUrl(d.id)}
                      target="_blank"
                      rel="noreferrer"
                      className="text-muted hover:text-ink mr-3 inline-flex"
                      aria-label="Open original"
                    ><ExternalLink size={14} /></a>
                    <button
                      onClick={() => remove(d.id)}
                      className="text-muted hover:text-red-400 inline-flex"
                      aria-label="Delete"
                    ><Trash2 size={14} /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
