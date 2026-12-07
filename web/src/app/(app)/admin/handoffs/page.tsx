import type { Metadata } from "next";
import { PageHeader } from "@/components/ui/card";
import { backendData } from "@/lib/backend";
import type { Handoff } from "@/lib/types";
import { HandoffQueue } from "./handoff-queue";

export const metadata: Metadata = { title: "Human handoffs" };

export default async function HandoffsPage() {
  const handoffs = await backendData<Handoff[]>("/admin/handoffs", []);
  return (
    <>
      <PageHeader eyebrow="Operate" title="Human handoff queue" description="Incidents the AI couldn't resolve. Full context is attached to each one." />
      <HandoffQueue handoffs={handoffs} />
    </>
  );
}
