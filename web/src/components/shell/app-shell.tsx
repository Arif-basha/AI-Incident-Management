"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BarChart3,
  Blocks,
  FlaskConical,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  Plus,
  Siren,
  Users,
  X,
  Activity,
  History,
  ShieldCheck,
} from "lucide-react";
import { cn } from "@/lib/cn";
import { Brand } from "@/components/ui/logo";
import { buttonClass } from "@/components/ui/button";
import type { SessionUser } from "@/lib/types";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  exact?: boolean;
}

const USER_NAV: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { href: "/incidents", label: "My incidents", icon: History },
];

const ADMIN_NAV: { title: string; items: NavItem[] }[] = [
  {
    title: "Operate",
    items: [
      { href: "/admin", label: "Overview", icon: LayoutDashboard, exact: true },
      { href: "/admin/handoffs", label: "Human handoffs", icon: Siren },
      { href: "/admin/incidents", label: "All incidents", icon: ListChecks },
    ],
  },
  {
    title: "Insights",
    items: [
      { href: "/admin/analytics", label: "Analytics", icon: BarChart3 },
      { href: "/admin/evaluation", label: "Model evaluation", icon: FlaskConical },
    ],
  },
  {
    title: "Platform",
    items: [
      { href: "/admin/users", label: "Users", icon: Users },
      { href: "/admin/system", label: "System health", icon: Activity },
      { href: "/admin/frameworks", label: "Frameworks", icon: Blocks },
    ],
  },
];

function NavLink({ item, onNavigate }: { item: NavItem; onNavigate: () => void }) {
  const pathname = usePathname();
  const active = item.exact ? pathname === item.href : pathname === item.href || pathname.startsWith(`${item.href}/`);
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
        active ? "bg-white/[0.07] text-fg" : "text-fg-muted hover:bg-white/5 hover:text-fg",
      )}
    >
      {active && (
        <span className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-gradient-to-b from-brand-400 to-cyan-400" />
      )}
      <Icon className={cn("size-[18px] transition-colors", active ? "text-brand-300" : "text-fg-dim group-hover:text-fg-muted")} />
      {item.label}
    </Link>
  );
}

function SidebarBody({ user, onNavigate }: { user: SessionUser; onNavigate: () => void }) {
  const router = useRouter();
  const [leaving, setLeaving] = useState(false);

  async function logout() {
    setLeaving(true);
    await fetch("/api/auth/logout", { method: "POST" }).catch(() => undefined);
    router.replace("/login");
    router.refresh();
  }

  return (
    <div className="flex h-full flex-col">
      <div className="px-5 pb-5 pt-6">
        <Brand />
      </div>

      {user.role === "user" && (
        <div className="px-4 pb-4">
          <Link href="/incidents/new" onClick={onNavigate} className={buttonClass("primary", "md", "w-full")}>
            <Plus className="size-4" /> New incident
          </Link>
        </div>
      )}

      <nav aria-label="Primary" className="flex-1 space-y-5 overflow-y-auto px-3 pb-4">
        {user.role === "admin" ? (
          ADMIN_NAV.map((group) => (
            <div key={group.title}>
              <p className="px-3 pb-1.5 text-[11px] font-medium uppercase tracking-[0.16em] text-fg-dim">{group.title}</p>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <NavLink key={item.href} item={item} onNavigate={onNavigate} />
                ))}
              </div>
            </div>
          ))
        ) : (
          <div className="space-y-0.5">
            {USER_NAV.map((item) => (
              <NavLink key={item.href} item={item} onNavigate={onNavigate} />
            ))}
          </div>
        )}
      </nav>

      <div className="border-t border-line p-3">
        <div className="flex items-center gap-3 rounded-xl bg-white/[0.04] p-2.5">
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand-500 to-violet-400 text-sm font-semibold uppercase text-white">
            {user.username.slice(0, 1)}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-fg">{user.username}</p>
            <p className="flex items-center gap-1 text-xs text-fg-dim">
              {user.role === "admin" && <ShieldCheck className="size-3 text-brand-300" aria-hidden />}
              {user.role === "admin" ? "Administrator" : "Member"}
            </p>
          </div>
          <button
            onClick={logout}
            disabled={leaving}
            aria-label="Sign out"
            title="Sign out"
            className="grid size-8 place-items-center rounded-lg text-fg-dim transition-colors hover:bg-white/10 hover:text-fg disabled:opacity-50"
          >
            <LogOut className="size-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export function AppShell({ user, children }: { user: SessionUser; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();

  // Close the drawer on route change and lock body scroll while it is open.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setOpen(false);
  }, [pathname]);
  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[272px_1fr]">
      {/* Desktop sidebar */}
      <aside className="glass sticky top-0 hidden h-dvh border-y-0 border-l-0 lg:block">
        <SidebarBody user={user} onNavigate={() => undefined} />
      </aside>

      {/* Mobile top bar */}
      <div className="glass sticky top-0 z-30 flex items-center justify-between border-x-0 border-t-0 px-4 py-3 lg:hidden">
        <Brand />
        <button
          onClick={() => setOpen(true)}
          aria-label="Open navigation"
          className="grid size-10 place-items-center rounded-xl border border-line text-fg-muted hover:text-fg"
        >
          <Menu className="size-5" />
        </button>
      </div>

      {/* Mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button aria-label="Close navigation" className="absolute inset-0 bg-black/60 backdrop-blur-sm animate-fade-in" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-[288px] max-w-[85vw] border-r border-line bg-ink-900 animate-fade-in">
            <button
              onClick={() => setOpen(false)}
              aria-label="Close navigation"
              className="absolute right-3 top-4 grid size-9 place-items-center rounded-lg text-fg-muted hover:bg-white/10 hover:text-fg"
            >
              <X className="size-5" />
            </button>
            <SidebarBody user={user} onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <main id="main" className="min-w-0">
        <div className="mx-auto w-full max-w-[1280px] px-4 py-8 sm:px-8 sm:py-10">{children}</div>
      </main>
    </div>
  );
}
