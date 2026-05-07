export default function SettingsPage() {
  const env = {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
  };
  return (
    <div className="max-w-3xl mx-auto p-8 space-y-6">
      <h1 className="text-xl font-semibold">Settings</h1>
      <p className="text-sm text-muted">
        Runtime settings live in the API&apos;s <code className="text-accent">.env</code>:
        model, top-k, rerank toggle, query rewriting. Edit there and restart the API.
      </p>
      <pre className="text-xs bg-panel border border-border rounded p-4 overflow-auto">
{`OPENAI_MODEL=gpt-5
RETRIEVAL_TOP_K=8
RETRIEVAL_PREFETCH=50
RERANK_ENABLED=true
QUERY_REWRITING_ENABLED=true
EMBEDDING_MODEL=BAAI/bge-m3
RERANKER_MODEL=BAAI/bge-reranker-v2-m3
WHISPER_MODEL=distil-large-v3`}
      </pre>
      <h2 className="text-sm font-medium text-muted">Web env</h2>
      <pre className="text-xs bg-panel border border-border rounded p-4">{JSON.stringify(env, null, 2)}</pre>
    </div>
  );
}
