"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { AlertCircle, CheckCircle2, ExternalLink, HandHelping, NotebookPen, PartyPopper, Siren } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClass } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { api } from "@/lib/client-api";
import { cn } from "@/lib/cn";
import { fmtDate, pct, timeAgo, truncate } from "@/lib/format";
import type { Handoff } from "@/lib/types";

function HandoffCard({ h, index }: { h: Handoff; index: number }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [showNotes, setShowNotes] = useState(false);
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const uuid = h.incident_uuid;

  async function run(key: string, path: string, body?: unknown, done?: () => void) {
    if (!uuid) return;
    setBusy(key);
    setErr(null);
    try {
      await api(`/api/backend/admin/incidents/${uuid}/${path}`, { body });
      done?.();
      router.refresh();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Action failed.");
    } finally {
      setBusy(null);
    }
  }

  const confidenceTone = h.ai_confidence >= 0.7 ? "ok" : h.ai_confidence >= 0.4 ? "warn" : "bad";

  return (
    <Card
      as="article"
      className={cn("overflow-hidden animate-fade-up", h.resolved_by_agent ? "border-ok/20" : "border-bad/25")}
    >
      <div className="relative p-5">
        <span
          aria-hidden
          className={cn("absolute inset-y-0 left-0 w-1", h.resolved_by_agent ? "bg-ok" : "bg-gradient-to-b from-bad to-bad/30")}
          style={{ animationDelay: `${index * 40}ms` }}
        />
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <h3 className="text-[15px] font-semibold leading-snug text-fg">{truncate(h.issue_summary, 160)}</h3>
            <div className="mt-2.5 flex flex-wrap items-center gap-2">
              {h.resolved_by_agent ? (
                <Badge tone="ok">
                  <CheckCircle2 className="size-3.5" aria-hidden /> Resolved {h.resolved_at ? timeAgo(h.resolved_at) : ""}
                </Badge>
              ) : (
                <Badge tone="bad" dot>
                  Pending
                </Badge>
              )}
              <Badge tone={confidenceTone}>AI confidence {pct(h.ai_confidence)}</Badge>
              <Badge>{h.username ?? `User ${h.user_id}`}</Badge>
              {h.assigned_to ? <Badge tone="brand">Assigned</Badge> : null}
              <span className="text-xs text-fg-dim" title={fmtDate(h.created_at)}>
                {timeAgo(h.created_at)}
              </span>
            </div>
          </div>
          {uuid && (
            <Link href={`/admin/incidents/${uuid}`} className={buttonClass("secondary", "sm")}>
              Open <ExternalLink className="size-3.5" aria-hidden />
            </Link>
          )}
        </div>

        <p className="mt-4 rounded-xl bg-white/[0.04] p-3.5 text-sm leading-relaxed text-fg-muted">
          <span className="font-medium text-fg">Why it escalated: </span>
          {truncate(h.escalation_reason || "—", 320)}
        </p>

        {h.agent_notes && (
          <div className="mt-3 rounded-xl border border-brand-400/20 bg-brand-500/10 p-3.5 text-sm">
            <p className="mb-1 text-xs font-medium uppercase tracking-wider text-brand-300">Agent notes</p>
            <p className="whitespace-pre-wrap text-fg">{h.agent_notes}</p>
          </div>
        )}

        {showNotes && (
          <div className="mt-3 space-y-3">
            <label htmlFor={`notes-${h.id}`} className="sr-only">
              Agent notes
            </label>
            <Textarea id={`notes-${h.id}`} rows={3} maxLength={4000} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Add a note for the team…" autoFocus />
            <div className="flex gap-2">
              <Button
                size="sm"
                loading={busy === "notes"}
                disabled={!notes.trim()}
                onClick={() =>
                  run("notes", "notes", { notes: notes.trim() }, () => {
                    setNotes("");
                    setShowNotes(false);
                  })
                }
              >
                Save note
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setShowNotes(false)}>
                Cancel
              </Button>
            </div>
          </div>
        )}

        {err && (
          <p role="alert" className="mt-3 flex items-start gap-2 rounded-xl border border-bad/30 bg-bad/10 p-3 text-sm text-bad">
            <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden /> {err}
          </p>
        )}

        {!h.resolved_by_agent && uuid && (
          <div className="mt-4 flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" loading={busy === "own"} disabled={!!h.assigned_to} onClick={() => run("own", "take-ownership")}>
              <HandHelping className="size-4" aria-hidden /> {h.assigned_to ? "Owned" : "Take ownership"}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => setShowNotes((v) => !v)}>
              <NotebookPen className="size-4" aria-hidden /> Add note
            </Button>
            <Button size="sm" variant="success" loading={busy === "resolve"} onClick={() => run("resolve", "resolve", {})}>
              <CheckCircle2 className="size-4" aria-hidden /> Mark resolved
            </Button>
          </div>
        )}
      </div>
    </Card>
  );
}

export function HandoffQueue({ handoffs }: { handoffs: Handoff[] }) {
  const [showResolved, setShowResolved] = useState(false);
  const visible = handoffs.filter((h) => showResolved || !h.resolved_by_agent);
  const pending = handoffs.filter((h) => !h.resolved_by_agent).length;

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-2 text-sm text-fg-muted" aria-live="polite">
          <Siren className="size-4 text-bad" aria-hidden />
          <span>
            <span className="font-semibold text-fg">{pending}</span> pending · {handoffs.length} total
          </span>
        </p>
        <label className="inline-flex cursor-pointer select-none items-center gap-2.5 text-sm text-fg-muted">
          <input
            type="checkbox"
            checked={showResolved}
            onChange={(e) => setShowResolved(e.target.checked)}
            className="size-4 rounded border-line bg-white/5 accent-brand-500"
          />
          Show resolved
        </label>
      </div>

      {visible.length === 0 ? (
        <div className="glass flex flex-col items-center rounded-2xl px-6 py-16 text-center">
          <span className="mb-4 grid size-14 place-items-center rounded-2xl border border-ok/30 bg-ok/10 text-ok">
            <PartyPopper className="size-7" aria-hidden />
          </span>
          <h3 className="text-base font-semibold text-fg">The queue is clear</h3>
          <p className="mt-1.5 max-w-sm text-sm text-fg-muted">No pending handoffs. The AI is handling everything it can.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {visible.map((h, i) => (
            <HandoffCard key={h.id} h={h} index={i} />
          ))}
        </div>
      )}
    </div>
  );
}
