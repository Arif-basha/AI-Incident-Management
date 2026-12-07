import type { Metadata } from "next";
import { Bot, Cable, Database, HardDrive, Layers, Server, Sparkles, TriangleAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, PageHeader } from "@/components/ui/card";
import { RefreshButton } from "@/components/ui/refresh-button";
import { backendFetch } from "@/lib/backend";
import type { AgentCardSummary, McpTool, SystemHealth } from "@/lib/types";

export const metadata: Metadata = { title: "System health" };

const EXPECTED_TOOLS = 5;
const EXPECTED_AGENTS = 3;

function toneFor(status: string): "ok" | "bad" | "warn" {
  const s = status.toLowerCase();
  if (s.includes("online") || s.includes("configured")) return "ok";
  if (s.includes("error") || s.includes("offline")) return "bad";
  return "warn";
}

const COMPONENTS: { key: keyof SystemHealth; label: string; icon: React.ReactNode }[] = [
  { key: "backend", label: "Backend API", icon: <Server className="size-5" aria-hidden /> },
  { key: "database", label: "Database", icon: <Database className="size-5" aria-hidden /> },
  { key: "chromadb", label: "ChromaDB", icon: <HardDrive className="size-5" aria-hidden /> },
  { key: "llm", label: "LLM (Anthropic)", icon: <Sparkles className="size-5" aria-hidden /> },
  { key: "rag", label: "RAG pipeline", icon: <Layers className="size-5" aria-hidden /> },
];

export default async function SystemPage() {
  const [healthRes, mcpRes, a2aRes] = await Promise.all([
    backendFetch<SystemHealth>("/system/health", { timeoutMs: 45_000 }),
    backendFetch<{ tools: McpTool[]; count: number }>("/mcp/tools/list"),
    backendFetch<{ agents: AgentCardSummary[]; count: number }>("/agents"),
  ]);

  const health = healthRes.ok ? healthRes.data : null;
  const mcp = mcpRes.ok ? mcpRes.data : null;
  const a2a = a2aRes.ok ? a2aRes.data : null;
  const mcpOk = !!mcp && mcp.count === EXPECTED_TOOLS;
  const a2aOk = !!a2a && a2a.count === EXPECTED_AGENTS;

  return (
    <>
      <PageHeader
        eyebrow="Operate"
        title="System health"
        description="Real-time status of every component and integrated protocol. Secrets are never displayed."
        actions={<RefreshButton />}
      />

      {!health ? (
        <div role="alert" className="glass flex items-start gap-3 rounded-2xl border-bad/30 p-5 text-sm text-fg-muted">
          <TriangleAlert className="mt-0.5 size-5 shrink-0 text-bad" aria-hidden />
          <p>
            {healthRes.ok
              ? "No health data was returned."
              : healthRes.error}{" "}
            The backend may still be initialising (for example building the vector store). Wait a moment and refresh.
          </p>
        </div>
      ) : (
        <>
          <section aria-label="Core components" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {COMPONENTS.map(({ key, label, icon }, i) => {
              const status = String(health[key] ?? "unknown");
              const tone = toneFor(status);
              return (
                <div key={key} className="glass glass-hover rounded-2xl p-5 animate-fade-up" style={{ animationDelay: `${i * 50}ms` }}>
                  <div className="flex items-center justify-between text-fg-muted">
                    {icon}
                    <Badge tone={tone} dot>
                      {tone === "ok" ? "Healthy" : tone === "bad" ? "Down" : "Check"}
                    </Badge>
                  </div>
                  <p className="mt-4 text-sm font-medium text-fg">{label}</p>
                  <p className="mt-0.5 break-words text-xs text-fg-dim">{status}</p>
                </div>
              );
            })}
          </section>

          <Card as="section" className="mt-6">
            <CardHeader title="Configuration" />
            <dl className="grid gap-px overflow-hidden rounded-b-2xl bg-line sm:grid-cols-2">
              {[
                ["LLM model", health.llm_model],
                ["Embedding model", health.embedding_model],
                ["ChromaDB path", health.chroma_path],
                ["Documents in vector DB", health.document_count != null ? String(health.document_count) : null],
              ].map(([k, v]) => (
                <div key={k} className="bg-ink-900/60 px-5 py-4">
                  <dt className="text-xs uppercase tracking-wider text-fg-dim">{k}</dt>
                  <dd className="mt-1 break-all font-mono text-sm text-fg">{v ?? "—"}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card as="section">
          <CardHeader
            icon={<Cable className="size-4" aria-hidden />}
            title="MCP tools"
            description="Model Context Protocol router"
            action={
              <Badge tone={mcpOk ? "ok" : "bad"} dot>
                {mcp ? `${mcp.count} registered` : "Unavailable"}
              </Badge>
            }
          />
          <ul className="divide-y divide-line">
            {(mcp?.tools ?? []).map((t) => (
              <li key={t.name} className="px-5 py-3">
                <p className="font-mono text-sm text-fg">{t.name}</p>
                {t.description && <p className="mt-0.5 text-[13px] text-fg-muted">{t.description}</p>}
              </li>
            ))}
            {!mcp && <li className="px-5 py-4 text-sm text-fg-muted">{mcpRes.ok ? "No tools." : mcpRes.error}</li>}
          </ul>
        </Card>

        <Card as="section">
          <CardHeader
            icon={<Bot className="size-4" aria-hidden />}
            title="A2A agents"
            description="Agent-to-Agent protocol router"
            action={
              <Badge tone={a2aOk ? "ok" : "bad"} dot>
                {a2a ? `${a2a.count} registered` : "Unavailable"}
              </Badge>
            }
          />
          <ul className="divide-y divide-line">
            {(a2a?.agents ?? []).map((a) => (
              <li key={a.id} className="px-5 py-3">
                <p className="text-sm text-fg">
                  <span className="font-mono">{a.id}</span> — {a.name}
                </p>
                {a.description && <p className="mt-0.5 text-[13px] text-fg-muted">{a.description}</p>}
                {a.url && <p className="mt-1 break-all font-mono text-xs text-fg-dim">{a.url}</p>}
              </li>
            ))}
            {!a2a && <li className="px-5 py-4 text-sm text-fg-muted">{a2aRes.ok ? "No agents." : a2aRes.error}</li>}
          </ul>
        </Card>
      </div>
    </>
  );
}
