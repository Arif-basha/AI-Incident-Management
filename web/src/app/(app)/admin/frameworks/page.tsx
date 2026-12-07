import type { Metadata } from "next";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, PageHeader } from "@/components/ui/card";
import { RefreshButton } from "@/components/ui/refresh-button";
import { backendFetch } from "@/lib/backend";
import type { AgentCardSummary, McpTool, SystemHealth } from "@/lib/types";

export const metadata: Metadata = { title: "Frameworks" };

const WORKFLOW_NODES: [string, string][] = [
  ["rag", "RAG retrieval via MCP search_knowledge_base"],
  ["l1_resolution", "CrewAI L1 Crew — first-response steps"],
  ["l1_verification", "Human pause — did L1 resolve it?"],
  ["diagnostics", "LLM-generated diagnostic question (MCP for RAG refresh)"],
  ["routing_decision", "LLM routes: L2 / MORE_DIAGNOSTICS / HUMAN_HANDOFF"],
  ["l2_resolution", "CrewAI L2 Crew — specialist analysis"],
  ["l2_verification", "Human pause — did L2 resolve it?"],
  ["l3_resolution", "CrewAI L3 Crew — expert analysis"],
  ["l3_verification", "Human pause — did L3 resolve it?"],
  ["human_handoff", "Escalate to human support agent"],
  ["generate_final_response", "Mark RESOLVED, write final message"],
  ["persist_incident", "Write full state to SQLite"],
];

const CREWS: [string, string, string][] = [
  ["L1 Crew", "IT Support Specialist — first-response troubleshooting", "backend/crews/l1_crew.py"],
  ["L2 Crew", "IT Systems Engineer — specialist root-cause analysis", "backend/crews/l2_crew.py"],
  ["L3 Crew", "IT Expert / SRE — deep expert investigation", "backend/crews/l3_crew.py"],
];

const REGISTRY: [string, string][] = [
  ["search_knowledge_base", "Semantic ChromaDB search — feeds RAG context to CrewAI"],
  ["create_incident", "Creates a new incident record in SQLite"],
  ["get_incident_status", "Fetches incident status + metadata from SQLite"],
  ["escalate_incident", "Marks incident ESCALATED, records escalation reason"],
  ["list_handoffs", "Returns pending human-handoff queue"],
];

const ARCHITECTURE = `Next.js (port 3000)  — server-side proxy, httpOnly session cookie
  │
  ▼
FastAPI (port 8000)  ← /auth  /incidents  /admin  /mcp  /agents
  │
  ▼
IncidentService
  │
  ▼
LangGraph Workflow (orchestrator — stateful, checkpointed)
  │
  ├── RAG Node ──────────────────────► MCPClient
  │                                      └─► POST /mcp/tools/call
  │                                            └─► search_knowledge_base → ChromaDB
  │
  ├── L1 Node ──► CrewAI L1 Crew  ◄── A2A AgentCard (l1_agent)
  ├── L2 Node ──► CrewAI L2 Crew  ◄── A2A AgentCard (l2_agent)
  ├── L3 Node ──► CrewAI L3 Crew  ◄── A2A AgentCard (l3_agent)
  │
  ├── Diagnostics Node ─────────────► MCPClient (RAG refresh on round 1)
  ├── Routing Decision ─────────────► L2 | MORE_DIAGNOSTICS | HUMAN_HANDOFF
  ├── Human Handoff ────────────────► SQLite HumanHandoff record
  └── Persist Incident ─────────────► SQLite Incident record (full state)

All LLM calls ────────────────────► Anthropic API (Claude)

MCP Server (also on port 8001 standalone)
  ├── search_knowledge_base  → RAG retriever → ChromaDB
  ├── create_incident        → SQLite
  ├── get_incident_status    → SQLite
  ├── escalate_incident      → SQLite
  └── list_handoffs          → SQLite

A2A Agent endpoints
  ├── GET  /agents               → list AgentCards
  ├── GET  /agents/{id}          → single AgentCard
  └── POST /agents/{id}/tasks    → delegate task → CrewAI crew`;

function Section({ title, badge, children }: { title: string; badge?: React.ReactNode; children: React.ReactNode }) {
  return (
    <Card as="section">
      <CardHeader title={title} action={badge} />
      <div className="space-y-4 p-5 text-sm leading-relaxed text-fg-muted">{children}</div>
    </Card>
  );
}

function Code({ children }: { children: React.ReactNode }) {
  return <code className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[12.5px] text-fg">{children}</code>;
}

function Pre({ children }: { children: string }) {
  return (
    <pre className="overflow-x-auto rounded-xl border border-line bg-black/30 p-4 font-mono text-[12.5px] leading-relaxed text-fg-muted">
      {children}
    </pre>
  );
}

function List({ items }: { items: [string, string][] }) {
  return (
    <ul className="divide-y divide-line rounded-xl border border-line">
      {items.map(([name, desc]) => (
        <li key={name} className="px-4 py-2.5">
          <span className="font-mono text-[13px] text-fg">{name}</span>
          <span className="text-fg-muted"> — {desc}</span>
        </li>
      ))}
    </ul>
  );
}

export default async function FrameworksPage() {
  const [healthRes, mcpRes, a2aRes] = await Promise.all([
    backendFetch<SystemHealth>("/system/health", { timeoutMs: 45_000 }),
    backendFetch<{ tools: McpTool[]; count: number }>("/mcp/tools/list"),
    backendFetch<{ agents: AgentCardSummary[]; count: number }>("/agents"),
  ]);
  const health = healthRes.ok ? healthRes.data : null;
  const mcp = mcpRes.ok ? mcpRes.data : null;
  const a2a = a2aRes.ok ? a2aRes.data : null;
  const online = (s?: string) => s === "online";

  return (
    <>
      <PageHeader
        eyebrow="Insights"
        title="Frameworks monitor"
        description="How FastAPI, LangGraph, MCP, A2A and CrewAI fit together. Secrets are never displayed."
        actions={<RefreshButton />}
      />

      <div className="space-y-6">
        <Section
          title="FastAPI — REST API layer"
          badge={
            <Badge tone={online(health?.backend) ? "ok" : "bad"} dot>
              {online(health?.backend) ? "Online" : "Offline"}
            </Badge>
          }
        >
          <p>
            Primary HTTP gateway. Exposes all REST endpoints, mounts the MCP tool router at <Code>/mcp</Code>, registers A2A
            discovery at <Code>/agents</Code>, and handles JWT authentication.
          </p>
          <div className="flex flex-wrap gap-2">
            <Badge tone={online(health?.database) ? "ok" : "bad"}>SQLite {online(health?.database) ? "online" : "offline"}</Badge>
            <Badge tone={online(health?.chromadb) ? "ok" : "bad"}>ChromaDB {online(health?.chromadb) ? "online" : "offline"}</Badge>
            {health?.llm_model && <Badge tone="brand">{health.llm_model}</Badge>}
            {health?.embedding_model && <Badge>{health.embedding_model}</Badge>}
          </div>
        </Section>

        <Section
          title="MCP — Model Context Protocol"
          badge={<Badge tone={mcp?.count === 5 ? "ok" : "bad"} dot>{mcp ? `${mcp.count} tools` : "Unavailable"}</Badge>}
        >
          <p>
            MCP is the single source of truth for operational tool calls. LangGraph nodes never touch RAG or the database
            directly — every call goes through <Code>MCPClient → POST /mcp/tools/call → handler → RAG / SQLite</Code>.
          </p>
          <List items={(mcp?.tools ?? []).map((t): [string, string] => [t.name, t.description ?? ""])} />
        </Section>

        <Section
          title="A2A — Agent-to-Agent protocol"
          badge={<Badge tone={a2a?.count === 3 ? "ok" : "bad"} dot>{a2a ? `${a2a.count} agents` : "Unavailable"}</Badge>}
        >
          <p>
            Each resolution tier has a formal <Code>AgentCard</Code>. Agents are discovered via <Code>GET /agents</Code> and
            delegated to via <Code>POST /agents/{"{id}"}/tasks</Code>.
          </p>
          <List items={(a2a?.agents ?? []).map((a): [string, string] => [a.id, `${a.name}${a.version ? ` v${a.version}` : ""}`])} />
        </Section>

        <Section title="CrewAI — multi-agent reasoning">
          <p>
            CrewAI powers the reasoning layer for L1, L2 and L3. Each tier has a dedicated single-agent Crew; LangGraph stays
            the orchestrator. Reasoning runs on Claude via the Anthropic API.
          </p>
          <List items={CREWS.map(([n, role, src]): [string, string] => [n, `${role} (${src})`])} />
        </Section>

        <Section title="LangGraph — workflow orchestration">
          <p>
            Top-level stateful graph: RAG → L1 → diagnostics → routing → L2/L3 → human handoff, with human-in-the-loop
            pause/resume and checkpointing.
          </p>
          <List items={WORKFLOW_NODES} />
        </Section>

        <Section title="MCP tool registry">
          <List items={REGISTRY} />
        </Section>

        <Section title="Full architecture flow">
          <Pre>{ARCHITECTURE}</Pre>
        </Section>
      </div>
    </>
  );
}
