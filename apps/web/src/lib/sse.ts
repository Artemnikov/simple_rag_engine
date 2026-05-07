/** Helper for POST-then-stream-SSE: EventSource doesn't support POST, so we use fetch
 *  and parse the SSE byte stream by hand. Calls back per named event. */
export type SseHandler = (event: string, data: string) => void;

export async function streamSseFromPost(
  url: string,
  body: unknown,
  onEvent: SseHandler,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "text/event-stream" },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok || !res.body) throw new Error(`SSE POST failed: ${res.status}`);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) return;
    buf += decoder.decode(value, { stream: true });
    // SSE frame delimiter is either CRLF CRLF (sse-starlette) or LF LF.
    // Find whichever closes the next frame first.
    while (true) {
      const idxCrlf = buf.indexOf("\r\n\r\n");
      const idxLf = buf.indexOf("\n\n");
      let idx = -1;
      let sep = 0;
      if (idxCrlf !== -1 && (idxLf === -1 || idxCrlf <= idxLf)) {
        idx = idxCrlf;
        sep = 4;
      } else if (idxLf !== -1) {
        idx = idxLf;
        sep = 2;
      }
      if (idx === -1) break;
      const raw = buf.slice(0, idx);
      buf = buf.slice(idx + sep);
      const ev = parseSseFrame(raw);
      if (ev) onEvent(ev.event, ev.data);
    }
  }
}

function parseSseFrame(raw: string): { event: string; data: string } | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of raw.split(/\r?\n/)) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).replace(/^ /, ""));
  }
  if (dataLines.length === 0) return null;
  return { event, data: dataLines.join("\n") };
}
