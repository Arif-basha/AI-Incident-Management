import { cn } from "@/lib/cn";

const base =
  "w-full rounded-xl border border-line bg-white/[0.04] px-3.5 text-sm text-fg placeholder:text-fg-dim transition-colors hover:border-line-strong focus:border-brand-400 focus:bg-white/[0.06] focus:outline-none focus:ring-2 focus:ring-brand-500/30 disabled:opacity-60";

export function Field({
  label,
  hint,
  children,
  htmlFor,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
  htmlFor?: string;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-[13px] font-medium text-fg-muted">
        {label}
      </label>
      {children}
      {hint && <p className="text-xs text-fg-dim">{hint}</p>}
    </div>
  );
}

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn(base, "h-11", className)} />;
}

export function Textarea({ className, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} className={cn(base, "resize-none py-3 leading-relaxed", className)} />;
}

export function Select({ className, children, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select {...props} className={cn(base, "h-10 appearance-none pr-8", className)}>
      {children}
    </select>
  );
}
