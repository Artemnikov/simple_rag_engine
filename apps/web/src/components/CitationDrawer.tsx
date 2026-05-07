"use client";
import { X, ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import type { Citation } from "@/lib/types";

type Props = { citation: Citation | null; onClose: () => void };

export function CitationDrawer({ citation, onClose }: Props) {
  if (!citation) return null;
  return (
    <aside className="fixed top-0 right-0 h-full w-[420px] bg-panel border-l border-border shadow-xl p-5 overflow-auto">
      <div className="flex items-start justify-between mb-3">
        <div>
          <div dir="auto" className="text-xs text-muted">[{citation.n}] {citation.title}</div>
          {(citation.section || citation.page !== null) && (
            <div dir="auto" className="text-xs text-muted mt-1">
              {citation.section}{citation.section && citation.page !== null ? " · " : ""}
              {citation.page !== null ? `p.${citation.page}` : ""}
            </div>
          )}
        </div>
        <button onClick={onClose} aria-label="Close" className="text-muted hover:text-ink">
          <X size={16} />
        </button>
      </div>
      <p dir="auto" className="text-sm leading-6 whitespace-pre-wrap">{citation.snippet}</p>
      <a
        href={api.originalUrl(citation.document_id)}
        target="_blank"
        rel="noreferrer"
        className="mt-4 inline-flex items-center gap-1 text-xs text-accent hover:underline"
      >
        <ExternalLink size={12} /> Open original
      </a>
    </aside>
  );
}
