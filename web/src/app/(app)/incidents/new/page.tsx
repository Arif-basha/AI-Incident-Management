import type { Metadata } from "next";
import { ChatWorkflow } from "@/components/incident/chat-workflow";

export const metadata: Metadata = { title: "New incident" };

export default function NewIncidentPage() {
  return <ChatWorkflow initial={null} />;
}
