import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { IncidentDetailView } from "@/components/incident/incident-detail-view";
import { backendFetch } from "@/lib/backend";
import type { Handoff, IncidentDetail } from "@/lib/types";
import { AdminActions } from "./admin-actions";

export const metadata: Metadata = { title: "Incident (admin)" };

export default async function AdminIncidentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const res = await backendFetch<IncidentDetail>(`/admin/incidents/${encodeURIComponent(id)}`);
  if (!res.ok) notFound();
  const incident = res.data;

  // Handoff records are keyed by internal id; use the exposed uuid to detect one.
  const handoffs = await backendFetch<Handoff[]>("/admin/handoffs");
  const handoff = handoffs.ok ? handoffs.data.find((h) => h.incident_uuid === incident.incident_id) : undefined;

  return (
    <IncidentDetailView
      incident={incident}
      backHref="/admin/incidents"
      backLabel="All incidents"
      sidebar={
        <>
          <AdminActions incidentId={incident.incident_id} status={incident.status} hasHandoff={!!handoff || incident.human_handoff} />
          {handoff?.agent_notes && (
            <div className="glass rounded-2xl p-5">
              <p className="mb-2 text-xs font-medium uppercase tracking-wider text-fg-dim">Agent notes</p>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-fg">{handoff.agent_notes}</p>
            </div>
          )}
        </>
      }
    />
  );
}
