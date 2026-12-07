import Link from "next/link";
import { ChevronRight, User } from "lucide-react";
import { LevelBadge, StatusBadge } from "@/components/ui/badge";
import { timeAgo, truncate } from "@/lib/format";
import type { IncidentListItem } from "@/lib/types";

export function IncidentRow({
  incident,
  href,
  showUser = false,
  index = 0,
}: {
  incident: IncidentListItem;
  href: string;
  showUser?: boolean;
  index?: number;
}) {
  return (
    <Link
      href={href}
      className="glass glass-hover group flex items-center gap-4 rounded-2xl p-4 animate-fade-up sm:p-5"
      style={{ animationDelay: `${Math.min(index, 10) * 40}ms` }}
    >
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] font-medium text-fg">{truncate(incident.user_query, 120)}</p>
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <StatusBadge status={incident.status} />
          {incident.resolution_level ? <LevelBadge level={incident.resolution_level} /> : null}
          {showUser && (
            <span className="inline-flex items-center gap-1 text-xs text-fg-muted">
              <User className="size-3.5" aria-hidden /> {incident.username ?? `User ${incident.user_id}`}
            </span>
          )}
          <span className="text-xs text-fg-dim">{timeAgo(incident.created_at)}</span>
          <span className="hidden font-mono text-xs text-fg-dim sm:inline">#{incident.incident_id.slice(0, 8)}</span>
        </div>
      </div>
      <ChevronRight className="size-5 shrink-0 text-fg-dim transition-transform group-hover:translate-x-0.5 group-hover:text-fg-muted" aria-hidden />
    </Link>
  );
}
