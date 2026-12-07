import Link from "next/link";
import { ArrowLeft, Calendar, Clock, Layers } from "lucide-react";
import { Conversation } from "@/components/incident/conversation";
import { IncidentSections } from "@/components/incident/incident-sections";
import { LevelBadge, StatusBadge } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { fmtDate } from "@/lib/format";
import type { IncidentDetail } from "@/lib/types";

function Meta({ icon, label, children }: { icon: React.ReactNode; label: string; children: React.ReactNode }) {
  return (
    <div className="glass rounded-2xl p-4">
      <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-fg-dim">
        {icon} {label}
      </p>
      <div className="mt-2 text-sm font-medium text-fg">{children}</div>
    </div>
  );
}

export function IncidentDetailView({
  incident,
  backHref,
  backLabel,
  actions,
  sidebar,
}: {
  incident: IncidentDetail;
  backHref: string;
  backLabel: string;
  actions?: React.ReactNode;
  sidebar?: React.ReactNode;
}) {
  return (
    <>
      <Link href={backHref} className="mb-5 inline-flex items-center gap-1.5 text-sm text-fg-muted transition-colors hover:text-fg">
        <ArrowLeft className="size-4" aria-hidden /> {backLabel}
      </Link>

      <header className="mb-8 animate-fade-up">
        <div className="flex flex-wrap items-center gap-2.5">
          <StatusBadge status={incident.status} />
          {incident.resolution_level ? <LevelBadge level={incident.resolution_level} /> : null}
          <span className="font-mono text-xs text-fg-dim">#{incident.incident_id}</span>
        </div>
        <h1 className="text-gradient mt-3 text-2xl font-semibold leading-snug tracking-tight sm:text-3xl">{incident.user_query}</h1>
        {incident.username && <p className="mt-2 text-sm text-fg-muted">Raised by {incident.username}</p>}
        {actions && <div className="mt-5 flex flex-wrap gap-3">{actions}</div>}
      </header>

      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        <Meta icon={<Calendar className="size-3.5" />} label="Created">
          {fmtDate(incident.created_at)}
        </Meta>
        <Meta icon={<Clock className="size-3.5" />} label="Last updated">
          {fmtDate(incident.updated_at)}
        </Meta>
        <Meta icon={<Layers className="size-3.5" />} label="Resolution path">
          {incident.resolution_level ? <LevelBadge level={incident.resolution_level} /> : <span className="text-fg-muted">Still in progress</span>}
        </Meta>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.15fr_1fr]">
        <Card as="section">
          <CardHeader title="Conversation" description="Full exchange between the user and the assistant" />
          <div className="p-5">
            {incident.conversation_history?.length ? (
              <Conversation messages={incident.conversation_history} />
            ) : (
              <p className="text-sm text-fg-muted">No conversation recorded.</p>
            )}
          </div>
        </Card>
        <div className="space-y-6">
          {sidebar}
          <IncidentSections incident={incident} />
        </div>
      </div>
    </>
  );
}
