/** Soft animated glow behind every page. Pure CSS, no JS. */
export function Ambient() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div className="bg-grid absolute inset-x-0 top-0 h-[560px]" />
      <div className="animate-float absolute -left-40 -top-40 size-[560px] rounded-full bg-brand-600/25 blur-[130px]" />
      <div
        className="animate-float absolute -right-52 top-1/4 size-[520px] rounded-full bg-cyan-400/10 blur-[130px]"
        style={{ animationDelay: "-4s" }}
      />
      <div
        className="animate-float absolute -bottom-60 left-1/3 size-[520px] rounded-full bg-violet-500/15 blur-[140px]"
        style={{ animationDelay: "-7s" }}
      />
    </div>
  );
}
