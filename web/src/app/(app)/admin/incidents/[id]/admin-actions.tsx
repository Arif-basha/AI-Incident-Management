"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, HandHelping, NotebookPen, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { api } from "@/lib/client-api";

export function AdminActions({
  incidentId,
  status,
  hasHandoff,
}: {
  incidentId: string;
  status: string;
  hasHandoff: boolean;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  async function run(key: string, path: string, body: unknown, success: string, after?: () => void) {
    setBusy(key);
    setMsg(null);
    try {
      await api(`/api/backend/admin/incidents/${incidentId}/${path}`, { body });
      setMsg({ ok: true, text: success });
      after?.();
      router.refresh();
    } catch (e) {
      setMsg({ ok: false, text: e instanceof Error ? e.message : "Action failed." });
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card as="section">
      <CardHeader title="Agent actions" description="Take ownership, leave notes, or close the incident" icon={<ShieldCheck className="size-4" />} />
      <div className="space-y-4 p-5">
        {hasHandoff ? (
          <>
            <label htmlFor="agent-notes" className="block text-[13px] font-medium text-fg-muted">
              Agent notes
            </label>
            <Textarea id="agent-notes" rows={3} maxLength={4000} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="What did you find or do?" />
          </>
        ) : (
          <p className="text-sm text-fg-muted">This incident has no human-handoff record, so ownership and notes aren&apos;t available. You can still resolve it.</p>
        )}

        <div className="flex flex-wrap gap-3">
          {hasHandoff && (
            <>
              <Button variant="secondary" loading={busy === "own"} onClick={() => run("own", "take-ownership", undefined, "You now own this incident.")}>
                <HandHelping className="size-4" aria-hidden /> Take ownership
              </Button>
              <Button
                variant="secondary"
                loading={busy === "notes"}
                disabled={!notes.trim()}
                onClick={() => run("notes", "notes", { notes: notes.trim() }, "Notes saved.", () => setNotes(""))}
              >
                <NotebookPen className="size-4" aria-hidden /> Save notes
              </Button>
            </>
          )}
          {status !== "RESOLVED" && (
            <Button
              variant="success"
              loading={busy === "resolve"}
              onClick={() => run("resolve", "resolve", { agent_notes: notes.trim() || undefined }, "Incident marked as resolved.", () => setNotes(""))}
            >
              <CheckCircle2 className="size-4" aria-hidden /> Mark resolved
            </Button>
          )}
        </div>

        <div aria-live="polite">
          {msg && (
            <p
              role={msg.ok ? "status" : "alert"}
              className={`flex items-start gap-2 rounded-xl border p-3 text-sm ${msg.ok ? "border-ok/30 bg-ok/10 text-ok" : "border-bad/30 bg-bad/10 text-bad"}`}
            >
              {msg.ok ? <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden /> : <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />}
              {msg.text}
            </p>
          )}
        </div>
      </div>
    </Card>
  );
}
