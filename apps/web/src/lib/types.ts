export type DocumentRow = {
  id: string;
  source_type: string;
  source_uri: string;
  title: string;
  lang: string | null;
  mime: string | null;
  size_bytes: number | null;
  status: "pending" | "parsing" | "embedding" | "ready" | "failed";
  error: string | null;
  created_at: string;
};

export type Job = {
  id: string;
  document_id: string;
  state: "queued" | "running" | "completed" | "failed";
  progress: number;
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

export type Citation = {
  n: number;
  chunk_id: string;
  document_id: string;
  title: string;
  snippet: string;
  page: number | null;
  section: string | null;
};
