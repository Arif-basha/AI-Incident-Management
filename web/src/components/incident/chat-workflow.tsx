"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowUp, Bot, CheckCircle2, ClipboardList, Plus, Siren, ThumbsDown, ThumbsUp } from "lucide-react";
import { Conversation } from "@/components/incident/conversation";
import { Button, buttonClass } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { api } from "@/lib/client-api";
import { cn } from "@/lib/cn";
import type { ChatMessage, WorkflowResponse } from "@/lib/types";

const STAGES: Record<string, { label: string; tone: string }> = {
  l1_resolution: { label: "L1 · First response", tone: "text-cyan-400" },
  diagnostics: { label: "Collecting diagnostics", tone: "text-brand-300" },
  routing_decision: { label: "Analysing diagnostics", tone: "text-brand-300" },
  l2_resolution: { label: "L2 · Specialist support", tone: "text-warn" },
  l3_resolution: { label: "L3 · Expert support", tone: "text-violet-400" },
};

const EXAMPLES = [
  "My VPN keeps timing out when I connect from home",
  "Outlook won't sync new emails since this morning",
  "Laptop fan is loud and the machine is extremely slow",
];

function Thinking({ label }: { label: string }) {
  return (
    <div className="flex items-center gap-3 animate-fade-in" role="status" aria-live="polite">
      <span className="grid size-8 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-cyan-400 text-white animate-pulse-ring">
        <Bot className="size-4" aria-hidden />
      </span>
      <div className="glass flex items-center gap-2 rounded-2xl rounded-tl-md px-4 py-3">
        <span className="flex gap-1" aria-hidden>
          {[0, 1, 2].map((i) => (
            <span key={i} className="size-1.5 animate-bounce rounded-full bg-brand-300" style={{ animationDelay: `${i * 150}ms` }} />
          ))}
        </span>
        <span className="text-sm text-fg-muted">{label}</span>
      </div>
    </div>
  );
}

export function ChatWorkflow({ initial }: { initial: WorkflowResponse | null }) {
  const [state, setState] = useState<WorkflowResponse | null>(initial);
  const [pending, setPending] = useState<ChatMessage | null>(null);
  const [busyLabel, setBusyLabel] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [startCount, setStartCount] = useState(initial?.conversation_history.length ?? 0);
  const endRef = useRef<HTMLDivElement>(null);

  const messages = [...(state?.conversation_history ?? []), ...(pending ? [pending] : [])];

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, busyLabel, state?.status]);

  function reset() {
    setState(null);
    setStartCount(0);
    setText("");
    setError(null);
  }

  async function start() {
    const query = text.trim();
    if (!query || busyLabel) return;
    setError(null);
    setPending({ role: "user", content: query });
    setBusyLabel("Searching the knowledge base and drafting a first response…");
    try {
      const next = await api<WorkflowResponse>("/api/backend/incidents", { body: { query } });
      setStartCount(1);
      setState(next);
      setText("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start the incident.");
    } finally {
      setPending(null);
      setBusyLabel(null);
    }
  }

  async function respond(input_type: "verification_yes" | "verification_no" | "diagnostic", user_input: string, label: string) {
    if (!state || busyLabel) return;
    setError(null);
    setPending({ role: "user", content: user_input });
    setBusyLabel(label);
    try {
      const next = await api<WorkflowResponse>(`/api/backend/incidents/${state.thread_id}/resume`, {
        body: { user_input, input_type },
      });
      setStartCount(state.conversation_history.length);
      setState(next);
      setText("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setPending(null);
      setBusyLabel(null);
    }
  }

  // ── Not started yet: compose the first message ──
  if (!state) {
    return (
      <div className="mx-auto flex min-h-[calc(100dvh-14rem)] max-w-3xl flex-col justify-center">
        {pending ? (
          <div className="space-y-5">
            <Conversation messages={[pending]} />
            {busyLabel && <Thinking label={busyLabel} />}
          </div>
        ) : (
          <div className="animate-fade-up">
            <div className="mb-8 text-center">
              <span className="mx-auto mb-5 grid size-14 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-cyan-400 text-white shadow-[0_14px_40px_-10px_rgb(99_102_241/0.8)]">
                <Bot className="size-7" aria-hidden />
              </span>
              <h1 className="text-gradient text-3xl font-semibold tracking-tight sm:text-4xl">What&apos;s going wrong?</h1>
              <p className="mx-auto mt-3 max-w-md text-[15px] text-fg-muted">
                Describe the problem in your own words. I&apos;ll search your knowledge base and walk you through a fix.
              </p>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void start();
              }}
              className="glass rounded-2xl p-2 shadow-[0_30px_80px_-40px_rgb(99_102_241/0.6)] focus-within:border-brand-400/60"
            >
              <label htmlFor="query" className="sr-only">
                Describe your issue
              </label>
              <Textarea
                id="query"
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                    e.preventDefault();
                    void start();
                  }
                }}
                rows={4}
                maxLength={4000}
                placeholder="e.g. My VPN is not connecting and I get a timeout error…"
                className="border-0 bg-transparent hover:border-0 focus:bg-transparent focus:ring-0"
              />
              <div className="flex items-center justify-between gap-3 px-2 pb-1">
                <p className="text-xs text-fg-dim">
                  <kbd className="rounded border border-line px-1.5 py-0.5 font-mono text-[10px]">Ctrl</kbd> +{" "}
                  <kbd className="rounded border border-line px-1.5 py-0.5 font-mono text-[10px]">Enter</kbd> to send
                </p>
                <Button type="submit" disabled={!text.trim()}>
                  Start troubleshooting <ArrowUp className="size-4" aria-hidden />
                </Button>
              </div>
            </form>

            {error && (
              <p role="alert" className="mt-4 flex items-start gap-2 rounded-xl border border-bad/30 bg-bad/10 p-3 text-sm text-bad">
                <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden /> {error}
              </p>
            )}

            <div className="mt-6 flex flex-wrap justify-center gap-2">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => setText(ex)}
                  className="glass glass-hover rounded-full px-3.5 py-1.5 text-[13px] text-fg-muted hover:text-fg"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>
    );
  }

  // ── Active / finished incident ──
  const stage = STAGES[state.current_node];
  const diagnosticQuestions = state.diagnostic_questions ?? [];
  const unanswered = diagnosticQuestions.filter((q) => q.answer === null || q.answer === undefined);
  const question = unanswered.at(-1)?.question ?? "Please share a few more details:";
  const finished = state.status === "RESOLVED" || state.status === "ESCALATED";
  const awaiting = state.awaiting_user_input && state.status === "IN_PROGRESS";

  return (
    <div className="mx-auto max-w-3xl">
      <div
        className={cn(
          "glass sticky top-3 z-10 mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-3 lg:top-5",
          state.status === "RESOLVED" && "border-ok/30",
          state.status === "ESCALATED" && "border-bad/30",
        )}
      >
        <div className="flex items-center gap-3">
          {state.status === "RESOLVED" ? (
            <CheckCircle2 className="size-5 text-ok" aria-hidden />
          ) : state.status === "ESCALATED" ? (
            <Siren className="size-5 text-bad" aria-hidden />
          ) : (
            <span className="size-2.5 rounded-full bg-brand-400 animate-pulse-ring" aria-hidden />
          )}
          <p className="text-sm font-medium text-fg">
            {state.status === "RESOLVED" ? (
              "Resolved"
            ) : state.status === "ESCALATED" ? (
              "Escalated to human support"
            ) : (
              <span className={stage?.tone}>{stage?.label ?? "In progress"}</span>
            )}
          </p>
        </div>
        <Link href={`/incidents/${state.incident_id}`} className="font-mono text-xs text-fg-dim hover:text-fg-muted">
          #{state.incident_id.slice(0, 8)}
        </Link>
      </div>

      <Conversation messages={messages} animateFrom={startCount} />
      {busyLabel && (
        <div className="mt-5">
          <Thinking label={busyLabel} />
        </div>
      )}

      {error && (
        <p role="alert" className="mt-5 flex items-start gap-2 rounded-xl border border-bad/30 bg-bad/10 p-3 text-sm text-bad">
          <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden /> {error}
        </p>
      )}

      {awaiting && !busyLabel && state.user_input_type === "verification" && (
        <div className="glass mt-6 rounded-2xl p-5 animate-fade-up">
          <p className="text-[15px] font-medium text-fg">Did this resolve your issue?</p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button variant="success" size="lg" onClick={() => respond("verification_yes", "Yes, resolved.", "Wrapping up…")}>
              <ThumbsUp className="size-4" aria-hidden /> Yes, it&apos;s fixed
            </Button>
            <Button variant="secondary" size="lg" onClick={() => respond("verification_no", "No, not resolved.", "Escalating to the next tier and analysing…")}>
              <ThumbsDown className="size-4" aria-hidden /> Still broken
            </Button>
          </div>
        </div>
      )}

      {awaiting && !busyLabel && state.user_input_type === "diagnostic" && (
        <form
          className="glass mt-6 rounded-2xl p-5 animate-fade-up"
          onSubmit={(e) => {
            e.preventDefault();
            const answer = text.trim();
            if (answer) void respond("diagnostic", answer, "Analysing your answer…");
          }}
        >
          <p className="text-[15px] font-medium text-fg">{question}</p>
          <label htmlFor="answer" className="sr-only">
            Your answer
          </label>
          <Textarea
            id="answer"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                const answer = text.trim();
                if (answer) void respond("diagnostic", answer, "Analysing your answer…");
              }
            }}
            rows={3}
            maxLength={4000}
            placeholder="Type your answer…  (Enter to send, Shift+Enter for a new line)"
            className="mt-3"
            autoFocus
          />
          <div className="mt-3 flex justify-end">
            <Button type="submit" disabled={!text.trim()}>
              Submit answer <ArrowUp className="size-4" aria-hidden />
            </Button>
          </div>
        </form>
      )}

      {finished && !busyLabel && (
        <div className="mt-6 flex flex-wrap gap-3 animate-fade-up">
          <Link href={`/incidents/${state.incident_id}`} className={buttonClass("secondary", "lg")}>
            <ClipboardList className="size-4" aria-hidden /> View full details
          </Link>
          <Button size="lg" onClick={reset}>
            <Plus className="size-4" aria-hidden /> New incident
          </Button>
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
