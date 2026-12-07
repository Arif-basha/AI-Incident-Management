import { cn } from "@/lib/cn";

export function Card({
  className,
  children,
  hover = false,
  as: Tag = "div",
}: {
  className?: string;
  children: React.ReactNode;
  hover?: boolean;
  as?: "div" | "section" | "article";
}) {
  return (
    <Tag className={cn("glass rounded-2xl", hover && "glass-hover", className)}>{children}</Tag>
  );
}

export function CardHeader({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
      <div className="flex min-w-0 items-center gap-3">
        {icon && (
          <span className="grid size-9 shrink-0 place-items-center rounded-xl border border-line bg-white/5 text-brand-300">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <h3 className="truncate text-[15px] font-semibold tracking-tight text-fg">{title}</h3>
          {description && <p className="mt-0.5 text-[13px] text-fg-muted">{description}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  eyebrow?: string;
}) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4 animate-fade-up">
      <div className="min-w-0">
        {eyebrow && (
          <p className="mb-2 text-xs font-medium uppercase tracking-[0.18em] text-brand-300">{eyebrow}</p>
        )}
        <h1 className="text-gradient text-3xl font-semibold tracking-tight sm:text-[34px]">{title}</h1>
        {description && <p className="mt-2 max-w-2xl text-[15px] text-fg-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="glass flex flex-col items-center rounded-2xl px-6 py-14 text-center">
      <span className="mb-4 grid size-12 place-items-center rounded-2xl border border-line bg-white/5 text-brand-300">
        {icon}
      </span>
      <h3 className="text-base font-semibold text-fg">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-sm text-fg-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  icon,
  tone = "brand",
  index = 0,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon?: React.ReactNode;
  tone?: "brand" | "ok" | "bad" | "warn" | "cyan";
  index?: number;
}) {
  const tones = {
    brand: "from-brand-500/25 text-brand-300",
    ok: "from-ok/25 text-ok",
    bad: "from-bad/25 text-bad",
    warn: "from-warn/25 text-warn",
    cyan: "from-cyan-400/25 text-cyan-400",
  } as const;
  return (
    <div
      className="glass glass-hover relative overflow-hidden rounded-2xl p-5 animate-fade-up"
      style={{ animationDelay: `${index * 60}ms` }}
    >
      <div
        aria-hidden
        className={cn("pointer-events-none absolute -right-8 -top-8 size-28 rounded-full bg-gradient-to-br to-transparent blur-2xl", tones[tone])}
      />
      <div className="relative flex items-start justify-between">
        <p className="text-[13px] font-medium text-fg-muted">{label}</p>
        {icon && <span className={cn("opacity-90", tones[tone].split(" ")[1])}>{icon}</span>}
      </div>
      <p className="relative mt-3 text-3xl font-semibold tracking-tight text-fg tabular-nums">{value}</p>
      {hint && <p className="relative mt-1 text-xs text-fg-dim">{hint}</p>}
    </div>
  );
}
