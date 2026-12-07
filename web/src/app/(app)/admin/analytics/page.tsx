import type { Metadata } from "next";
import { CheckCircle2, Clock, Siren, Ticket } from "lucide-react";
import { IncidentsOverTime, ResolutionDonut, StatusBars, UserBars } from "@/components/charts/charts";
import { Card, CardHeader, PageHeader, Stat } from "@/components/ui/card";
import { backendFetch } from "@/lib/backend";
import type { Analytics } from "@/lib/types";

export const metadata: Metadata = { title: "Analytics" };

function formatMinutes(m: number | null): string {
  if (m === null || m === undefined) return "N/A";
  if (m < 1) return "<1 min";
  if (m < 60) return `${m.toFixed(0)} min`;
  if (m < 1440) return `${(m / 60).toFixed(1)} h`;
  return `${(m / 1440).toFixed(1)} d`;
}

export default async function AnalyticsPage() {
  const res = await backendFetch<Analytics>("/admin/analytics");
  if (!res.ok) {
    return (
      <>
        <PageHeader eyebrow="Insights" title="Analytics" />
        <p role="alert" className="glass rounded-2xl border-bad/30 p-5 text-sm text-bad">
          Couldn&apos;t load analytics: {res.error}
        </p>
      </>
    );
  }
  const d = res.data;
  const levels = Object.entries(d.by_resolution_level)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name: name === "HUMAN_HANDOFF" ? "Human" : name, value }));
  const statuses = Object.entries(d.by_status).map(([name, value]) => ({ name, value }));

  return (
    <>
      <PageHeader eyebrow="Insights" title="Analytics" description="Incident volume, outcomes, and who is raising them." />

      <section aria-label="Key metrics" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat index={0} label="Total incidents" value={d.total} icon={<Ticket className="size-5" />} tone="brand" />
        <Stat index={1} label="Resolution rate" value={`${d.resolution_rate.toFixed(1)}%`} icon={<CheckCircle2 className="size-5" />} tone="ok" />
        <Stat index={2} label="Escalation rate" value={`${d.escalation_rate.toFixed(1)}%`} icon={<Siren className="size-5" />} tone="bad" />
        <Stat index={3} label="Avg. resolution time" value={formatMinutes(d.avg_resolution_minutes)} icon={<Clock className="size-5" />} tone="warn" />
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card as="section" className="lg:col-span-2">
          <CardHeader title="Incidents over time" description="Daily volume, last 30 days" />
          <div className="h-72 p-4" role="img" aria-label="Area chart of incidents per day over the last 30 days">
            <IncidentsOverTime data={d.time_series} />
          </div>
        </Card>
        <Card as="section">
          <CardHeader title="Resolution level" description="Which tier closed each incident" />
          <div className="h-72 p-4" role="img" aria-label="Donut chart of incidents by resolution level">
            <ResolutionDonut data={levels} />
          </div>
        </Card>
        <Card as="section">
          <CardHeader title="Status" description="Current state of all incidents" />
          <div className="h-72 p-4" role="img" aria-label="Bar chart of incidents by status">
            <StatusBars data={statuses} />
          </div>
        </Card>
        <Card as="section" className="lg:col-span-2">
          <CardHeader title="Top reporters" description="Users raising the most incidents" />
          <div className="p-4" style={{ height: Math.max(200, d.by_user.length * 40 + 40) }} role="img" aria-label="Bar chart of incidents per user">
            <UserBars data={d.by_user} />
          </div>
        </Card>
      </div>
    </>
  );
}
