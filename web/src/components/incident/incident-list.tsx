"use client";

import { useMemo, useState } from "react";
import { Search, SearchX } from "lucide-react";
import { IncidentRow } from "@/components/incident/incident-row";
import { EmptyState } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import type { IncidentListItem } from "@/lib/types";

export function IncidentList({
  incidents,
  basePath,
  showUser = false,
  showLevelFilter = false,
}: {
  incidents: IncidentListItem[];
  basePath: string;
  showUser?: boolean;
  showLevelFilter?: boolean;
}) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("ALL");
  const [level, setLevel] = useState("ALL");

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return incidents.filter(
      (i) =>
        (status === "ALL" || i.status === status) &&
        (level === "ALL" || i.resolution_level === level) &&
        (!needle ||
          i.user_query.toLowerCase().includes(needle) ||
          (i.username ?? "").toLowerCase().includes(needle) ||
          i.incident_id.toLowerCase().startsWith(needle)),
    );
  }, [incidents, q, status, level]);

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-fg-dim" aria-hidden />
          <label htmlFor="incident-search" className="sr-only">
            Search incidents
          </label>
          <Input id="incident-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search issue, user or ID…" className="pl-10" />
        </div>
        <label className="sr-only" htmlFor="status-filter">
          Status
        </label>
        <Select id="status-filter" value={status} onChange={(e) => setStatus(e.target.value)} className="w-44">
          <option value="ALL">All statuses</option>
          <option value="IN_PROGRESS">In progress</option>
          <option value="RESOLVED">Resolved</option>
          <option value="ESCALATED">Escalated</option>
        </Select>
        {showLevelFilter && (
          <>
            <label className="sr-only" htmlFor="level-filter">
              Resolution level
            </label>
            <Select id="level-filter" value={level} onChange={(e) => setLevel(e.target.value)} className="w-44">
              <option value="ALL">All levels</option>
              <option value="L1">L1</option>
              <option value="L2">L2</option>
              <option value="L3">L3</option>
              <option value="HUMAN_HANDOFF">Human handoff</option>
            </Select>
          </>
        )}
      </div>

      <p className="mb-3 text-[13px] text-fg-dim" aria-live="polite">
        {filtered.length} of {incidents.length} incident{incidents.length === 1 ? "" : "s"}
      </p>

      {filtered.length === 0 ? (
        <EmptyState icon={<SearchX className="size-6" />} title="No matches" description="Try a different search or clear the filters." />
      ) : (
        <div className="space-y-3">
          {filtered.map((inc, i) => (
            <IncidentRow key={inc.incident_id} incident={inc} href={`${basePath}/${inc.incident_id}`} showUser={showUser} index={i} />
          ))}
        </div>
      )}
    </div>
  );
}
