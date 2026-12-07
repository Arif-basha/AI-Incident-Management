import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Bot, GitBranch, LifeBuoy, SearchCheck } from "lucide-react";
import { Ambient } from "@/components/shell/ambient";
import { Brand } from "@/components/ui/logo";
import { getSession, homeFor } from "@/lib/session";
import { AuthForm } from "./auth-form";

export const metadata: Metadata = { title: "Sign in" };

const FEATURES = [
  { icon: SearchCheck, title: "Grounded in your knowledge base", text: "Answers are retrieved from your own runbooks with RAG." },
  { icon: GitBranch, title: "L1 → L2 → L3 escalation", text: "Specialist agents take over automatically when a tier can't resolve it." },
  { icon: LifeBuoy, title: "Human handoff when it matters", text: "Full context travels with the ticket, so nobody starts from zero." },
];

export default async function LoginPage() {
  const session = await getSession();
  if (session.status === "ok") redirect(homeFor(session.user.role));

  return (
    <div className="relative min-h-dvh lg:grid lg:grid-cols-[1.1fr_1fr]">
      <Ambient />

      <section className="hidden flex-col justify-between p-12 lg:flex xl:p-16">
        <Brand />
        <div className="max-w-xl animate-fade-up">
          <span className="glass mb-6 inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium text-brand-300">
            <Bot className="size-3.5" aria-hidden /> AI-powered IT support
          </span>
          <h1 className="text-gradient text-5xl font-semibold leading-[1.08] tracking-tight xl:text-6xl">
            Resolve incidents in minutes, not hours.
          </h1>
          <p className="mt-5 max-w-md text-lg text-fg-muted">
            A tiered AI assistant that troubleshoots with you, learns from your docs, and hands off to a human only when needed.
          </p>
          <ul className="mt-10 space-y-5">
            {FEATURES.map(({ icon: Icon, title, text }, i) => (
              <li key={title} className="flex gap-4 animate-fade-up" style={{ animationDelay: `${150 + i * 90}ms` }}>
                <span className="glass grid size-10 shrink-0 place-items-center rounded-xl text-brand-300">
                  <Icon className="size-5" aria-hidden />
                </span>
                <div>
                  <p className="font-medium text-fg">{title}</p>
                  <p className="text-sm text-fg-muted">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-fg-dim">LangGraph · CrewAI · MCP · A2A</p>
      </section>

      <section className="flex min-h-dvh items-center justify-center p-6 lg:min-h-0">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <Brand />
          </div>
          <AuthForm offline={session.status === "offline"} />
        </div>
      </section>
    </div>
  );
}
