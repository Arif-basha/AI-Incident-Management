export type Role = "user" | "admin";
export type IncidentStatus = "IN_PROGRESS" | "RESOLVED" | "ESCALATED";
export type ResolutionLevel = "L1" | "L2" | "L3" | "HUMAN_HANDOFF";

export interface SessionUser {
  id: number;
  username: string;
  email: string;
  role: Role;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user_id: number;
  username: string;
  role: Role;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system" | string;
  content: string;
}

export interface DiagnosticQuestion {
  question_id?: string;
  question: string;
  answer?: string | null;
}

export interface DiagnosticAnswer {
  question_id: string;
  answer: string;
}

/** AI analysis blobs differ per tier; all fields are optional. */
export interface Analysis {
  root_cause_hypothesis?: string;
  root_cause_analysis?: string;
  root_cause?: string;
  confidence?: number;
  resolution_steps?: string[];
  verification_steps?: string[];
  recommended_actions?: string[];
  summary?: string;
  [key: string]: unknown;
}

export interface RetrievedDocument {
  source?: string;
  content?: string;
  [key: string]: unknown;
}

export interface IncidentListItem {
  incident_id: string;
  thread_id: string;
  user_id: number;
  username?: string | null;
  user_query: string;
  status: IncidentStatus;
  resolution_level?: ResolutionLevel | "" | null;
  created_at: string;
  updated_at?: string | null;
  human_handoff: boolean;
}

export interface IncidentDetail extends IncidentListItem {
  retrieved_documents?: RetrievedDocument[] | null;
  l1_resolution?: Analysis | null;
  diagnostic_questions?: DiagnosticQuestion[] | null;
  diagnostic_answers?: DiagnosticAnswer[] | null;
  routing_decision?: string | null;
  routing_confidence?: number | null;
  routing_reason?: string | null;
  missing_information?: unknown[] | null;
  l2_analysis?: Analysis | null;
  l2_resolved?: boolean | null;
  l3_analysis?: Analysis | null;
  l3_resolved?: boolean | null;
  human_handoff_reason?: string | null;
  final_response?: string | null;
  conversation_history?: ChatMessage[] | null;
}

export interface WorkflowResponse {
  incident_id: string;
  thread_id: string;
  awaiting_user_input: boolean;
  user_input_type: "verification" | "diagnostic" | "none" | string;
  current_node: string;
  status: IncidentStatus;
  conversation_history: ChatMessage[];
  diagnostic_questions?: DiagnosticQuestion[] | null;
  diagnostic_answers?: DiagnosticAnswer[] | null;
  l1_resolution?: Analysis | null;
  l2_analysis?: Analysis | null;
  l3_analysis?: Analysis | null;
  routing_decision?: string | null;
  human_handoff: boolean;
  human_handoff_reason?: string | null;
  final_response?: string | null;
  resolution_level?: ResolutionLevel | "" | null;
}

export interface UserStats {
  total: number;
  resolved: number;
  escalated: number;
  in_progress: number;
}

export interface DashboardStats extends UserStats {
  l1_resolved: number;
  l2_resolved: number;
  l3_resolved: number;
  human_handoff: number;
  resolution_rate: number;
  escalation_rate: number;
}

export interface Analytics extends DashboardStats {
  time_series: { date: string; count: number }[];
  by_resolution_level: Record<string, number>;
  by_status: Record<string, number>;
  by_user: { username: string; count: number }[];
  avg_resolution_minutes: number | null;
}

export interface Handoff {
  id: number;
  incident_id: number;
  incident_uuid?: string | null;
  user_id: number;
  username?: string | null;
  issue_summary: string;
  escalation_reason: string;
  ai_confidence: number;
  l1_summary?: string | null;
  l2_summary?: string | null;
  l3_summary?: string | null;
  diagnostics_summary?: string | null;
  assigned_to?: number | null;
  assigned_at?: string | null;
  agent_notes?: string | null;
  resolved_by_agent: boolean;
  resolved_at?: string | null;
  created_at: string;
}

export interface ManagedUser {
  id: number;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  updated_at?: string | null;
  incident_count?: number | null;
}

export const EVAL_METRICS = [
  "faithfulness",
  "answer_relevancy",
  "contextual_relevancy",
  "contextual_precision",
  "contextual_recall",
] as const;
export type EvalMetric = (typeof EVAL_METRICS)[number];

export interface EvaluationResult extends Partial<Record<EvalMetric, number | null>> {
  test_case_id: string;
  overall_score?: number | null;
}

export interface EvaluationSummary {
  total_cases: number;
  averages: Partial<Record<EvalMetric | "overall_score", number | null>>;
  results: EvaluationResult[];
}

export interface SystemHealth {
  backend: string;
  database: string;
  chromadb: string;
  llm: string;
  rag: string;
  llm_model?: string | null;
  embedding_model?: string | null;
  chroma_path?: string | null;
  document_count?: number | null;
}

export interface McpTool {
  name: string;
  description?: string;
  inputSchema?: { required?: string[] };
}

export interface AgentCardSummary {
  id: string;
  name: string;
  description?: string;
  url?: string;
  version?: string;
  skills?: { name?: string }[];
}
