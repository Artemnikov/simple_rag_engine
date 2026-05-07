"use client";
import { Children, isValidElement, type ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Citation } from "@/lib/types";

type Props = {
  text: string;
  citations: Citation[];
  onSelect: (c: Citation) => void;
};

/** Renders the answer as markdown and replaces every `[n]` token in text nodes
 *  with a clickable citation chip. Streams safely — partial markdown renders best-effort. */
export function AnswerWithCitations({ text, citations, onSelect }: Props) {
  const byN = new Map(citations.map((c) => [c.n, c]));

  const wrap = (children: ReactNode): ReactNode =>
    Children.map(children, (child) => {
      if (typeof child === "string") return splitText(child, byN, onSelect);
      // Recurse into element children so [n] inside <em>, <strong>, etc. still gets chips.
      if (isValidElement(child)) {
        const props = child.props as { children?: ReactNode };
        if (props.children !== undefined) {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          return { ...child, props: { ...(child.props as object), children: wrap(props.children) } } as any;
        }
      }
      return child;
    });

  const components: Components = {
    p: ({ children }) => <p dir="auto">{wrap(children)}</p>,
    li: ({ children }) => <li dir="auto">{wrap(children)}</li>,
    strong: ({ children }) => <strong>{wrap(children)}</strong>,
    em: ({ children }) => <em>{wrap(children)}</em>,
    h1: ({ children }) => <h1 dir="auto">{wrap(children)}</h1>,
    h2: ({ children }) => <h2 dir="auto">{wrap(children)}</h2>,
    h3: ({ children }) => <h3 dir="auto">{wrap(children)}</h3>,
    h4: ({ children }) => <h4 dir="auto">{wrap(children)}</h4>,
    blockquote: ({ children }) => <blockquote dir="auto">{wrap(children)}</blockquote>,
  };

  return (
    <div className="md-answer text-sm leading-7">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  );
}

function splitText(
  text: string,
  byN: Map<number, Citation>,
  onSelect: (c: Citation) => void,
): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /\[(\d+)\]/g;
  let last = 0;
  let key = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const n = parseInt(m[1], 10);
    out.push(
      <CitationChip
        key={`c-${key++}`}
        n={n}
        citation={byN.get(n)}
        onSelect={onSelect}
      />,
    );
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

function CitationChip({
  n,
  citation,
  onSelect,
}: {
  n: number;
  citation: Citation | undefined;
  onSelect: (c: Citation) => void;
}) {
  const enabled = !!citation;
  return (
    <button
      type="button"
      disabled={!enabled}
      onClick={() => citation && onSelect(citation)}
      className={`inline-flex items-center justify-center min-w-[1.5rem] h-5 px-1 mx-0.5 rounded text-xs align-baseline ${
        enabled ? "bg-accent/20 hover:bg-accent/40 text-accent" : "bg-bg text-muted"
      }`}
      aria-label={`Source ${n}`}
    >
      {n}
    </button>
  );
}
