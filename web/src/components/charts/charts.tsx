"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const PALETTE = ["#22d3ee", "#fbbf24", "#a78bfa", "#fb7185", "#64748b", "#34d399"];
const AXIS = { fill: "#9aa1c7", fontSize: 12 } as const;
const TOOLTIP_STYLE = {
  contentStyle: {
    background: "rgba(14,17,34,0.96)",
    border: "1px solid rgba(255,255,255,0.12)",
    borderRadius: 12,
    color: "#eef0ff",
    fontSize: 13,
    boxShadow: "0 12px 40px -12px rgba(0,0,0,0.6)",
  },
  itemStyle: { color: "#eef0ff" },
  labelStyle: { color: "#9aa1c7", marginBottom: 4 },
  cursor: { fill: "rgba(255,255,255,0.04)" },
} as const;

function Empty({ text }: { text: string }) {
  return <div className="grid h-full place-items-center text-sm text-fg-dim">{text}</div>;
}

export function IncidentsOverTime({ data }: { data: { date: string; count: number }[] }) {
  if (!data.some((d) => d.count > 0)) return <Empty text="No incidents in the last 30 days" />;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#6366f1" stopOpacity={0.55} />
            <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
        <XAxis dataKey="date" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v: string) => v.slice(5)} interval={4} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} allowDecimals={false} />
        <Tooltip {...TOOLTIP_STYLE} />
        <Area type="monotone" dataKey="count" name="Incidents" stroke="#818cf8" strokeWidth={2.5} fill="url(#areaFill)" />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function ResolutionDonut({ data }: { data: { name: string; value: number }[] }) {
  const total = data.reduce((s, d) => s + d.value, 0);
  if (total === 0) return <Empty text="No resolution data yet" />;
  return (
    <div className="flex h-full flex-col items-center gap-3 sm:flex-row">
      <div className="relative h-full min-h-[180px] w-full flex-1">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius="62%" outerRadius="88%" paddingAngle={3} stroke="none">
              {data.map((_, i) => (
                <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
              ))}
            </Pie>
            <Tooltip {...TOOLTIP_STYLE} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 grid place-items-center">
          <div className="text-center">
            <p className="text-2xl font-semibold tabular-nums text-fg">{total}</p>
            <p className="text-xs text-fg-dim">total</p>
          </div>
        </div>
      </div>
      <ul className="grid w-full grid-cols-2 gap-x-4 gap-y-2 sm:w-auto sm:grid-cols-1">
        {data.map((d, i) => (
          <li key={d.name} className="flex items-center gap-2 text-sm text-fg-muted">
            <span className="size-2.5 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} aria-hidden />
            <span className="flex-1">{d.name}</span>
            <span className="tabular-nums text-fg">{d.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const STATUS_COLORS: Record<string, string> = { RESOLVED: "#34d399", ESCALATED: "#fb7185", IN_PROGRESS: "#fbbf24" };

export function StatusBars({ data }: { data: { name: string; value: number }[] }) {
  if (data.every((d) => d.value === 0)) return <Empty text="No status data yet" />;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
        <XAxis dataKey="name" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v: string) => v.replace("_", " ").toLowerCase()} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} allowDecimals={false} />
        <Tooltip {...TOOLTIP_STYLE} />
        <Bar dataKey="value" name="Incidents" radius={[8, 8, 0, 0]} maxBarSize={56}>
          {data.map((d) => (
            <Cell key={d.name} fill={STATUS_COLORS[d.name] ?? "#6366f1"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function UserBars({ data }: { data: { username: string; count: number }[] }) {
  if (data.length === 0) return <Empty text="No user activity yet" />;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 12, left: 8, bottom: 0 }}>
        <CartesianGrid stroke="rgba(255,255,255,0.06)" horizontal={false} />
        <XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} allowDecimals={false} />
        <YAxis type="category" dataKey="username" tick={AXIS} tickLine={false} axisLine={false} width={90} />
        <Tooltip {...TOOLTIP_STYLE} />
        <Bar dataKey="count" name="Incidents" fill="#818cf8" radius={[0, 8, 8, 0]} maxBarSize={22} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function MetricsRadar({ data }: { data: { metric: string; value: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <RadarChart data={data} outerRadius="72%">
        <PolarGrid stroke="rgba(255,255,255,0.12)" />
        <PolarAngleAxis dataKey="metric" tick={AXIS} />
        <Tooltip {...TOOLTIP_STYLE} />
        <Radar dataKey="value" name="Score" stroke="#22d3ee" strokeWidth={2} fill="#6366f1" fillOpacity={0.35} />
      </RadarChart>
    </ResponsiveContainer>
  );
}
