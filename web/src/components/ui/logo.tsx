export function Logo({ size = 36 }: { size?: number }) {
  return (
    <span
      className="grid shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-cyan-400 shadow-[0_8px_24px_-6px_rgb(99_102_241/0.8)]"
      style={{ width: size, height: size }}
      aria-hidden
    >
      <svg viewBox="0 0 24 24" width={size * 0.58} height={size * 0.58} fill="none">
        <path d="M12 3l7.5 3.2v5.3c0 4.3-3.1 7.4-7.5 9.5-4.4-2.1-7.5-5.2-7.5-9.5V6.2z" fill="#05060d" fillOpacity=".28" />
        <path d="M8.6 12.3l2.5 2.5 4.4-4.8" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  );
}

export function Brand() {
  return (
    <div className="flex items-center gap-3">
      <Logo />
      <div className="leading-tight">
        <p className="text-[15px] font-semibold tracking-tight text-fg">Incident AI</p>
        <p className="text-[11px] text-fg-dim">Resolve faster, escalate smarter</p>
      </div>
    </div>
  );
}
