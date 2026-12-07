import type { Metadata } from "next";
import { Bot, CheckCircle2, CircleDashed, Siren, Ticket, TrendingUp, UserRoundCheck } from "lucide-react";
import { IncidentRow } from "@/components/incident/incident-row";
import { Card, CardHeader, PageHeader, Stat } from "@/components/ui/card";
import { ButtonLink } from "@/components/ui/button";
import { backendData } from "@/lib/backend";
import type { DashboardStats, IncidentListItem } from "@/lib/types";

export const metadata: Metadata = { title: "Admin overview" };

const ZERO: DashboardStats = {
  total: 0,
  resolved: 0,
  escalated: 0,
  in_progress: 0,
  l1_resolved: 0,
  l2_resolved: 0,
  l3_resolved: 0,
  human_handoff: 0,
  resolution_rate: 0,
  escalation_rate: 0,
};

export default async function AdminOverview() {
  const [stats, incidents] = await Promise.all([
    backendData<DashboardStats>("/admin/dashboard", ZERO),
    backendData<IncidentListItem[]>("/admin/incidents?limit=6", []),
  ]);

  const tiers = [
    { label: "L1 · First response", value: stats.l1_resolved, bar: "from-cyan-400 to-cyan-400/60" },
    { label: "L2 · Specialist", value: stats.l2_resolved, bar: "from-warn to-warn/60" },
    { label: "L3 · Expert", value: stats.l3_resolved, bar: "from-violet-400 to-violet-400/60" },
    { label: "Human handoff", value: stats.human_handoff, bar: "from-bad to-bad/60" },
  ];
  const tierMax = Math.max(1, ...tiers.map((t) => t.value));
  const aiResolved = stats.l1_resolved + stats.l2_resolved + stats.l3_resolved;
  const aiShare = stats.total ? (aiResolved / stats.total) * 100 : 0;

  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Operations overview"
        description="How the AI tiers are performing and what needs a human."
        actions={
          <ButtonLink href="/admin/handoffs" variant={stats.escalated > 0 ? "danger" : "secondary"}>
            <Siren className="size-4" /> Handoff queue
          </ButtonLink>
        }
      />

      <section aria-label="Key metrics" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat index={0} label="Total incidents" value={stats.total} icon={<Ticket className="size-5" />} tone="brand" />
        <Stat index={1} label="Resolved" value={stats.resolved} hint={`${stats.resolution_rate}% resolution rate`} icon={<CheckCircle2 className="size-5" />} tone="ok" />
        <Stat index={2} label="Escalated" value={stats.escalated} hint={`${stats.escalation_rate}% escalation rate`} icon={<Siren className="size-5" />} tone="bad" />
        <Stat index={3} label="In progress" value={stats.in_progress} icon={<CircleDashed className="size-5" />} tone="warn" />
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.4fr]">
        <Card as="section" className="animate-fade-up" >
          <CardHeader title="Resolution by tier" description="Where incidents get solved" icon={<Bot className="size-4" />} />
          <div className="space-y-5 p-5">
            {tiers.map((t) => (
              <div key={t.label}>
                <div className="mb-1.5 flex justify-between text-sm">
                  <span className="text-fg-muted">{t.label}</span>
                  <span className="font-medium tabular-nums text-fg">{t.value}</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-white/[0.07]">
                  <div className={`h-full rounded-full bg-gradient-to-r ${t.bar}`} style={{ width: `${(t.value / tierMax) * 100}%` }} />
                </div>
              </div>
            ))}
            <div className="flex items-center gap-3 rounded-xl border border-line bg-white/[0.03] p-3.5">
              <TrendingUp className="size-5 shrink-0 text-ok" aria-hidden />
              <p className="text-sm text-fg-muted">
                <span className="font-semibold text-fg">{aiShare.toFixed(0)}%</span> of all incidents were fully resolved by AI without human involvement.
              </p>
            </div>
          </div>
        </Card>

        <Card as="section" className="animate-fade-up">
          <CardHeader
            title="Latest incidents"
            description="Most recent activity across all users"
            icon={<UserRoundCheck className="size-4" />}
            action={
              <ButtonLink href="/admin/incidents" variant="ghost" size="sm">
                View all
              </ButtonLink>
            }
          />
          <div className="space-y-3 p-4">
            {incidents.length === 0 ? (
              <p className="py-8 text-center text-sm text-fg-muted">No incidents yet.</p>
            ) : (
              incidents.map((inc, i) => <IncidentRow key={inc.incident_id} incident={inc} href={`/admin/incidents/${inc.incident_id}`} showUser index={i} />)
            )}
          </div>
        </Card>
      </div>
    </>
  );
}
