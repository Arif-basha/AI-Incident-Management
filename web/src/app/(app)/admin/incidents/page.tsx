import type { Metadata } from "next";
import { Inbox } from "lucide-react";
import { IncidentList } from "@/components/incident/incident-list";
import { EmptyState, PageHeader } from "@/components/ui/card";
import { backendData } from "@/lib/backend";
import type { IncidentListItem } from "@/lib/types";

export const metadata: Metadata = { title: "All incidents" };

export default async function AllIncidentsPage() {
  const incidents = await backendData<IncidentListItem[]>("/admin/incidents?limit=500", []);
  return (
    <>
      <PageHeader eyebrow="Operate" title="All incidents" description="Every incident across all users. Search and filter to find what you need." />
      {incidents.length === 0 ? (
        <EmptyState icon={<Inbox className="size-6" />} title="No incidents yet" description="Incidents raised by users will appear here." />
      ) : (
        <IncidentList incidents={incidents} basePath="/admin/incidents" showUser showLevelFilter />
      )}
    </>
  );
}
