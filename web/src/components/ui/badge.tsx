import { CheckCircle2, CircleDashed, Siren } from "lucide-react";
import { cn } from "@/lib/cn";
import { levelLabel } from "@/lib/format";

export function Badge({
  tone = "neutral",
  children,
  className,
  dot = false,
}: {
  tone?: "neutral" | "brand" | "ok" | "bad" | "warn" | "cyan" | "violet";
  children: React.ReactNode;
  className?: string;
  dot?: boolean;
}) {
  const tones = {
    neutral: "border-line bg-white/5 text-fg-muted",
    brand: "border-brand-400/30 bg-brand-500/15 text-brand-300",
    ok: "border-ok/30 bg-ok/10 text-ok",
    bad: "border-bad/30 bg-bad/10 text-bad",
    warn: "border-warn/30 bg-warn/10 text-warn",
    cyan: "border-cyan-400/30 bg-cyan-400/10 text-cyan-400",
    violet: "border-violet-400/30 bg-violet-400/10 text-violet-400",
  } as const;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium",
        tones[tone],
        className,
      )}
    >
      {dot && <span className="size-1.5 rounded-full bg-current" aria-hidden />}
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  if (status === "RESOLVED")
    return (
      <Badge tone="ok">
        <CheckCircle2 className="size-3.5" aria-hidden /> Resolved
      </Badge>
    );
  if (status === "ESCALATED")
    return (
      <Badge tone="bad">
        <Siren className="size-3.5" aria-hidden /> Escalated
      </Badge>
    );
  return (
    <Badge tone="warn">
      <CircleDashed className="size-3.5 animate-spin [animation-duration:3s]" aria-hidden /> In progress
    </Badge>
  );
}

export function LevelBadge({ level }: { level?: string | null }) {
  const tone =
    level === "L1" ? "cyan" : level === "L2" ? "warn" : level === "L3" ? "violet" : level === "HUMAN_HANDOFF" ? "bad" : "neutral";
  return <Badge tone={tone}>{levelLabel(level)}</Badge>;
}
