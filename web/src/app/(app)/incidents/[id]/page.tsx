import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Play } from "lucide-react";
import { ChatWorkflow } from "@/components/incident/chat-workflow";
import { IncidentDetailView } from "@/components/incident/incident-detail-view";
import { buttonClass } from "@/components/ui/button";
import { backendFetch } from "@/lib/backend";
import type { IncidentDetail, WorkflowResponse } from "@/lib/types";

export const metadata: Metadata = { title: "Incident" };

/** Rebuild the pending prompt (if any) from a persisted in-progress incident. */
function toWorkflowState(i: IncidentDetail): WorkflowResponse {
  const questions = i.diagnostic_questions ?? [];
  const pendingQuestion = questions.some((q) => q.answer === null || q.answer === undefined);
  const awaitingL3 = !!i.l3_analysis && Object.keys(i.l3_analysis).length > 0 && i.l3_resolved == null;
  const awaitingL2 = !!i.l2_analysis && Object.keys(i.l2_analysis).length > 0 && i.l2_resolved == null;
  const awaitingL1 = !!i.l1_resolution && Object.keys(i.l1_resolution).length > 0 && !pendingQuestion && questions.length === 0;

  const inputType = pendingQuestion ? "diagnostic" : awaitingL3 || awaitingL2 || awaitingL1 ? "verification" : "none";
  return {
    incident_id: i.incident_id,
    thread_id: i.thread_id,
    awaiting_user_input: inputType !== "none",
    user_input_type: inputType,
    current_node: awaitingL3 ? "l3_resolution" : awaitingL2 ? "l2_resolution" : pendingQuestion ? "diagnostics" : "l1_resolution",
    status: i.status,
    conversation_history: i.conversation_history ?? [],
    diagnostic_questions: i.diagnostic_questions,
    diagnostic_answers: i.diagnostic_answers,
    l1_resolution: i.l1_resolution,
    l2_analysis: i.l2_analysis,
    l3_analysis: i.l3_analysis,
    routing_decision: i.routing_decision,
    human_handoff: i.human_handoff,
    human_handoff_reason: i.human_handoff_reason,
    final_response: i.final_response,
    resolution_level: i.resolution_level,
  };
}

export default async function IncidentPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ resume?: string }>;
}) {
  const [{ id }, { resume }] = await Promise.all([params, searchParams]);
  const res = await backendFetch<IncidentDetail>(`/incidents/${encodeURIComponent(id)}`);
  if (!res.ok) notFound();
  const incident = res.data;

  if (resume === "1" && incident.status === "IN_PROGRESS") {
    return <ChatWorkflow initial={toWorkflowState(incident)} />;
  }

  return (
    <IncidentDetailView
      incident={incident}
      backHref="/incidents"
      backLabel="My incidents"
      actions={
        incident.status === "IN_PROGRESS" ? (
          <Link href={`/incidents/${incident.incident_id}?resume=1`} className={buttonClass("primary", "lg")}>
            <Play className="size-4" aria-hidden /> Continue troubleshooting
          </Link>
        ) : null
      }
    />
  );
}
