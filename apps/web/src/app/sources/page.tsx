"use client";
import { useState } from "react";
import { UploadZone } from "@/components/UploadZone";
import { UrlIngestForm } from "@/components/UrlIngestForm";
import { JobsList } from "@/components/JobsList";

export default function SourcesPage() {
  const [jobs, setJobs] = useState<string[]>([]);

  return (
    <div className="max-w-3xl mx-auto p-8 space-y-6">
      <h1 className="text-xl font-semibold">Add sources</h1>
      <UploadZone onIngested={(jobId) => setJobs((j) => [jobId, ...j])} />
      <UrlIngestForm onIngested={(jobIds) => setJobs((j) => [...jobIds, ...j])} />
      {jobs.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm text-muted">Recent jobs</h2>
          <JobsList jobIds={jobs} />
        </section>
      )}
    </div>
  );
}
