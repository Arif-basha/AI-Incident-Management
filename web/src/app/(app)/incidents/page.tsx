import type { Metadata } from "next";
import { Inbox, Plus } from "lucide-react";
import { IncidentList } from "@/components/incident/incident-list";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/card";
import { backendData } from "@/lib/backend";
import type { IncidentListItem } from "@/lib/types";

export const metadata: Metadata = { title: "My incidents" };

export default async function MyIncidentsPage() {
  const incidents = await backendData<IncidentListItem[]>("/incidents/history?limit=200", []);
  return (
    <>
      <PageHeader
        eyebrow="History"
        title="My incidents"
        description="Everything you've raised, with its resolution path."
        actions={
          <ButtonLink href="/incidents/new">
            <Plus className="size-4" /> New incident
          </ButtonLink>
        }
      />
      {incidents.length === 0 ? (
        <EmptyState
          icon={<Inbox className="size-6" />}
          title="Nothing here yet"
          description="Your incidents will show up here once you raise one."
          action={<ButtonLink href="/incidents/new">Raise an incident</ButtonLink>}
        />
      ) : (
        <IncidentList incidents={incidents} basePath="/incidents" />
      )}
    </>
  );
}
