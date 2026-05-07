"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { FileText, Library, MessageSquare, Settings } from "lucide-react";
import type { ReactNode } from "react";

const NAV = [
  { href: "/sources", label: "Sources", Icon: FileText },
  { href: "/library", label: "Library", Icon: Library },
  { href: "/chat", label: "Chat", Icon: MessageSquare },
  { href: "/settings", label: "Settings", Icon: Settings },
] as const;

export function Layout({ children }: { children: ReactNode }) {
  const path = usePathname();
  return (
    <div className="min-h-screen flex">
      <aside className="w-56 border-r border-border bg-panel flex flex-col">
        <div className="px-4 py-5 text-lg font-semibold">Document RAG</div>
        <nav className="flex-1 px-2 space-y-1">
          {NAV.map(({ href, label, Icon }) => {
            const active = path?.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={clsx(
                  "flex items-center gap-2 rounded px-3 py-2 text-sm",
                  active ? "bg-bg text-ink" : "text-muted hover:text-ink hover:bg-bg/60",
                )}
              >
                <Icon size={16} />
                {label}
              </Link>
            );
          })}
        </nav>
      </aside>
      <main className="flex-1 overflow-auto">{children}</main>
    </div>
  );
}
