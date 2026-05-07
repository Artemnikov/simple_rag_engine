/** API client. Default base = http://localhost:8000; override via NEXT_PUBLIC_API_URL. */
import type { DocumentRow, Job } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const api = {
  base: API,

  async listDocuments(): Promise<DocumentRow[]> {
    const r = await fetch(`${API}/documents`);
    if (!r.ok) throw new Error(`listDocuments ${r.status}`);
    return r.json();
  },

  async deleteDocument(id: string): Promise<void> {
    const r = await fetch(`${API}/documents/${id}`, { method: "DELETE" });
    if (!r.ok && r.status !== 204) throw new Error(`deleteDocument ${r.status}`);
  },

  async ingestFile(file: File): Promise<{ document_id: string; job_id: string }> {
    const fd = new FormData();
    fd.append("file", file);
    const r = await fetch(`${API}/ingest/file`, { method: "POST", body: fd });
    if (!r.ok) throw new Error(`ingestFile ${r.status}`);
    return r.json();
  },

  async ingestUrl(payload: {
    url: string;
    title?: string;
    crawl_depth?: number;
    same_domain?: boolean;
    max_pages?: number;
  }): Promise<{ document_id?: string; job_id?: string; document_ids?: string[]; job_ids?: string[] }> {
    const r = await fetch(`${API}/ingest/url`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!r.ok) throw new Error(`ingestUrl ${r.status}`);
    return r.json();
  },

  async getJob(id: string): Promise<Job> {
    const r = await fetch(`${API}/jobs/${id}`);
    if (!r.ok) throw new Error(`getJob ${r.status}`);
    return r.json();
  },

  jobStreamUrl(id: string): string {
    return `${API}/jobs/${id}/stream`;
  },

  originalUrl(id: string): string {
    return `${API}/originals/${id}/file`;
  },
};
