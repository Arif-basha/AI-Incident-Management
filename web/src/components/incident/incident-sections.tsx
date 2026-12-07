import { CheckCircle2, ChevronDown, CircleHelp, FileText, Siren, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Markdown } from "@/components/ui/markdown";
import { cn } from "@/lib/cn";
import { pct } from "@/lib/format";
import type { Analysis, DiagnosticAnswer, DiagnosticQuestion, IncidentDetail, RetrievedDocument } from "@/lib/types";

function Section({
  title,
  icon,
  badge,
  defaultOpen = false,
  tone = "brand",
  children,
}: {
  title: string;
  icon: React.ReactNode;
  badge?: React.ReactNode;
  defaultOpen?: boolean;
  tone?: "brand" | "cyan" | "warn" | "violet" | "bad" | "ok";
  children: React.ReactNode;
}) {
  const tones = {
    brand: "text-brand-300",
    cyan: "text-cyan-400",
    warn: "text-warn",
    violet: "text-violet-400",
    bad: "text-bad",
    ok: "text-ok",
  } as const;
  return (
    <details open={defaultOpen} className="group glass overflow-hidden rounded-2xl">
      <summary className="flex cursor-pointer list-none items-center gap-3 px-5 py-4 transition-colors hover:bg-white/[0.03] [&::-webkit-details-marker]:hidden">
        <span className={cn("grid size-8 shrink-0 place-items-center rounded-lg border border-line bg-white/5", tones[tone])}>{icon}</span>
        <span className="flex-1 text-[15px] font-medium text-fg">{title}</span>
        {badge}
        <ChevronDown className="size-4 text-fg-dim transition-transform group-open:rotate-180" aria-hidden />
      </summary>
      <div className="border-t border-line px-5 py-4">{children}</div>
    </details>
  );
}

function StepList({ title, items, ordered = true }: { title: string; items?: string[]; ordered?: boolean }) {
  if (!items?.length) return null;
  const Tag = ordered ? "ol" : "ul";
  return (
    <div className="mt-4">
      <p className="mb-2 text-xs font-medium uppercase tracking-wider text-fg-dim">{title}</p>
      <Tag className={cn("space-y-2 text-sm text-fg", ordered ? "list-decimal" : "list-disc", "pl-5 marker:text-brand-400")}>
        {items.map((s, i) => (
          <li key={i} className="pl-1 leading-relaxed">
            {s}
          </li>
        ))}
      </Tag>
    </div>
  );
}

function AnalysisBody({ data, rootKeys }: { data: Analysis; rootKeys: (keyof Analysis)[] }) {
  const root = rootKeys.map((k) => data[k]).find((v): v is string => typeof v === "string" && v.length > 0);
  return (
    <div>
      {root && (
        <div>
          <p className="mb-1 text-xs font-medium uppercase tracking-wider text-fg-dim">Root cause</p>
          <p className="text-sm leading-relaxed text-fg">{root}</p>
        </div>
      )}
      {typeof data.confidence === "number" && (
        <div className="mt-4">
          <div className="mb-1.5 flex justify-between text-xs text-fg-muted">
            <span>Confidence</span>
            <span className="tabular-nums text-fg">{pct(data.confidence)}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-white/10" role="progressbar" aria-valuenow={Math.round(data.confidence * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Confidence">
            <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-cyan-400" style={{ width: `${Math.min(100, Math.max(0, data.confidence * 100))}%` }} />
          </div>
        </div>
      )}
      <StepList title="Resolution steps" items={data.resolution_steps} />
      <StepList title="Recommended actions" items={data.recommended_actions} />
      <StepList title="Verification" items={data.verification_steps} ordered={false} />
      {data.summary && <p className="mt-4 text-sm text-fg-muted">{data.summary}</p>}
    </div>
  );
}

function Outcome({ resolved }: { resolved?: boolean | null }) {
  if (resolved === null || resolved === undefined) return null;
  return resolved ? (
    <Badge tone="ok">
      <CheckCircle2 className="size-3.5" aria-hidden /> Resolved
    </Badge>
  ) : (
    <Badge tone="bad">
      <XCircle className="size-3.5" aria-hidden /> Not resolved
    </Badge>
  );
}

function hasKeys(o?: object | null): o is object {
  return !!o && Object.keys(o).length > 0;
}

export function IncidentSections({ incident }: { incident: IncidentDetail }) {
  const docs: RetrievedDocument[] = incident.retrieved_documents ?? [];
  const questions: DiagnosticQuestion[] = incident.diagnostic_questions ?? [];
  const answers: DiagnosticAnswer[] = incident.diagnostic_answers ?? [];
  const answerMap = new Map(answers.map((a) => [a.question_id, a.answer]));

  return (
    <div className="space-y-3">
      {hasKeys(incident.l1_resolution) && (
        <Section title="Level 1 · First response" icon={<FileText className="size-4" />} tone="cyan">
          <AnalysisBody data={incident.l1_resolution!} rootKeys={["root_cause_hypothesis", "root_cause"]} />
        </Section>
      )}

      {questions.length > 0 && (
        <Section title="Diagnostics" icon={<CircleHelp className="size-4" />} tone="brand" badge={<Badge>{questions.length} questions</Badge>}>
          <dl className="space-y-4">
            {questions.map((q, i) => (
              <div key={q.question_id ?? i}>
                <dt className="text-sm font-medium text-fg">{q.question}</dt>
                <dd className="mt-1 rounded-lg bg-white/[0.04] px-3 py-2 text-sm text-fg-muted">
                  {(q.question_id && answerMap.get(q.question_id)) || q.answer || "Not answered"}
                </dd>
              </div>
            ))}
          </dl>
          {incident.routing_reason && (
            <p className="mt-4 text-xs text-fg-dim">
              Routing: <span className="text-fg-muted">{incident.routing_decision}</span> — {incident.routing_reason}
            </p>
          )}
        </Section>
      )}

      {hasKeys(incident.l2_analysis) && (
        <Section title="Level 2 · Specialist analysis" icon={<FileText className="size-4" />} tone="warn" badge={<Outcome resolved={incident.l2_resolved} />}>
          <AnalysisBody data={incident.l2_analysis!} rootKeys={["root_cause_analysis", "root_cause"]} />
        </Section>
      )}

      {hasKeys(incident.l3_analysis) && (
        <Section title="Level 3 · Expert investigation" icon={<FileText className="size-4" />} tone="violet" badge={<Outcome resolved={incident.l3_resolved} />}>
          <AnalysisBody data={incident.l3_analysis!} rootKeys={["root_cause", "root_cause_analysis"]} />
        </Section>
      )}

      {incident.human_handoff && (
        <Section title="Escalated to a human agent" icon={<Siren className="size-4" />} tone="bad" defaultOpen>
          <p className="text-sm leading-relaxed text-fg">{incident.human_handoff_reason || "No reason recorded."}</p>
        </Section>
      )}

      {docs.length > 0 && (
        <Section title="Knowledge base sources" icon={<FileText className="size-4" />} badge={<Badge>{docs.length} docs</Badge>}>
          <ul className="space-y-3">
            {docs.map((d, i) => (
              <li key={i} className="rounded-xl bg-white/[0.04] p-3">
                <p className="text-xs font-medium text-brand-300">{d.source ?? `Source ${i + 1}`}</p>
                <p className="mt-1 line-clamp-4 text-sm text-fg-muted">{d.content}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {incident.final_response && (
        <Section title="Final response" icon={<CheckCircle2 className="size-4" />} tone="ok" defaultOpen>
          <Markdown>{incident.final_response}</Markdown>
        </Section>
      )}
    </div>
  );
}
