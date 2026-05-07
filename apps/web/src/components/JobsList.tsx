"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Job } from "@/lib/types";

type Props = { jobIds: string[] };

export function JobsList({ jobIds }: Props) {
  const [jobs, setJobs] = useState<Record<string, Job>>({});

  useEffect(() => {
    const sources = jobIds.map((id) => {
      const es = new EventSource(api.jobStreamUrl(id));
      es.addEventListener("job", (e) => {
        const job = JSON.parse((e as MessageEvent).data) as Job;
        setJobs((prev) => ({ ...prev, [job.id]: job }));
      });
      es.addEventListener("done", () => es.close());
      es.onerror = () => es.close();
      return es;
    });
    return () => { for (const es of sources) es.close(); };
  }, [jobIds.join(",")]);  // eslint-disable-line react-hooks/exhaustive-deps

  if (jobIds.length === 0) return null;
  return (
    <ul className="space-y-1 text-sm">
      {jobIds.map((id) => {
        const j = jobs[id];
        return (
          <li key={id} className="flex items-center gap-3 p-2 rounded bg-panel border border-border">
            <span className="text-muted text-xs w-12">{j?.state ?? "queued"}</span>
            <div className="flex-1 h-2 bg-bg rounded overflow-hidden">
              <div className="h-full bg-accent" style={{ width: `${Math.round((j?.progress ?? 0) * 100)}%` }} />
            </div>
            <span className="text-muted text-xs w-16 text-right">
              {j ? `${Math.round(j.progress * 100)}%` : "—"}
            </span>
            {j?.error && <span className="text-xs text-red-400 truncate max-w-xs">{j.error}</span>}
          </li>
        );
      })}
    </ul>
  );
}
