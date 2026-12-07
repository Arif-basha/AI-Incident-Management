import type { Metadata } from "next";
import { Inbox, Plus, Sparkles } from "lucide-react";
import { IncidentRow } from "@/components/incident/incident-row";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState, PageHeader, Stat } from "@/components/ui/card";
import { backendData } from "@/lib/backend";
import { requireUser } from "@/lib/session";
import type { IncidentListItem, UserStats } from "@/lib/types";
import { CheckCircle2, CircleDashed, Siren, Ticket } from "lucide-react";

export const metadata: Metadata = { title: "Dashboard" };

export default async function UserDashboard() {
  const user = await requireUser();
  const [stats, incidents] = await Promise.all([
    backendData<UserStats>("/incidents/stats", { total: 0, resolved: 0, escalated: 0, in_progress: 0 }),
    backendData<IncidentListItem[]>("/incidents/history", []),
  ]);
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  return (
    <>
      <PageHeader
        eyebrow="Dashboard"
        title={`${greeting}, ${user.username}`}
        description="Describe a problem and get guided, step-by-step help. Track everything you've raised below."
        actions={
          <ButtonLink href="/incidents/new" size="lg">
            <Plus className="size-4" /> New incident
          </ButtonLink>
        }
      />

      <section aria-label="Your statistics" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat index={0} label="Total incidents" value={stats.total} icon={<Ticket className="size-5" />} tone="brand" />
        <Stat index={1} label="Resolved" value={stats.resolved} icon={<CheckCircle2 className="size-5" />} tone="ok" />
        <Stat index={2} label="Escalated" value={stats.escalated} icon={<Siren className="size-5" />} tone="bad" />
        <Stat index={3} label="In progress" value={stats.in_progress} icon={<CircleDashed className="size-5" />} tone="warn" />
      </section>

      <section aria-labelledby="recent" className="mt-10">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="recent" className="text-lg font-semibold tracking-tight text-fg">
            Recent incidents
          </h2>
          {incidents.length > 5 && (
            <ButtonLink href="/incidents" variant="ghost" size="sm">
              View all
            </ButtonLink>
          )}
        </div>
        {incidents.length === 0 ? (
          <EmptyState
            icon={<Inbox className="size-6" />}
            title="No incidents yet"
            description="Start your first one and the assistant will help you troubleshoot."
            action={
              <ButtonLink href="/incidents/new">
                <Sparkles className="size-4" /> Start troubleshooting
              </ButtonLink>
            }
          />
        ) : (
          <div className="space-y-3">
            {incidents.slice(0, 5).map((inc, i) => (
              <IncidentRow key={inc.incident_id} incident={inc} href={`/incidents/${inc.incident_id}`} index={i} />
            ))}
          </div>
        )}
      </section>
    </>
  );
}
