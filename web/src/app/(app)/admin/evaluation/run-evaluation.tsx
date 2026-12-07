"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/client-api";

export function RunEvaluation() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  async function run() {
    setBusy(true);
    setMsg(null);
    try {
      const r = await api<{ run_id?: string; count?: number }>("/api/backend/admin/evaluations/run", { body: {} });
      setMsg({ ok: true, text: `Run ${r.run_id?.slice(0, 8) ?? ""} complete · ${r.count ?? 0} test cases` });
      router.refresh();
    } catch (e) {
      setMsg({ ok: false, text: e instanceof Error ? e.message : "Evaluation failed." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-2">
      <Button onClick={run} loading={busy} size="lg">
        <Play className="size-4" aria-hidden /> {busy ? "Running… this can take minutes" : "Run evaluation"}
      </Button>
      <div aria-live="polite">
        {msg && (
          <p className={`flex items-center gap-1.5 text-xs ${msg.ok ? "text-ok" : "text-bad"}`}>
            {msg.ok ? <CheckCircle2 className="size-3.5" aria-hidden /> : <AlertCircle className="size-3.5" aria-hidden />} {msg.text}
          </p>
        )}
      </div>
    </div>
  );
}
