"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, ServerCrash } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { cn } from "@/lib/cn";

type Mode = "login" | "register";

async function post(path: string, body: unknown): Promise<{ ok: boolean; data: Record<string, unknown> }> {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = (await res.json().catch(() => ({}))) as Record<string, unknown>;
  return { ok: res.ok, data };
}

export function AuthForm({ offline }: { offline: boolean }) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("login");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [identity, setIdentity] = useState("");

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
    setNotice(null);
  }

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    const form = new FormData(e.currentTarget);
    const password = String(form.get("password") ?? "");
    setBusy(true);
    try {
      if (mode === "login") {
        const { ok, data } = await post("/api/auth/login", { username: String(form.get("username") ?? ""), password });
        if (!ok) {
          setError(String(data.error ?? "Sign-in failed."));
          return;
        }
        router.replace(data.role === "admin" ? "/admin" : "/dashboard");
        router.refresh();
      } else {
        const username = String(form.get("username") ?? "");
        const { ok, data } = await post("/api/auth/register", {
          username,
          email: String(form.get("email") ?? ""),
          password,
        });
        if (!ok) {
          setError(String(data.error ?? "Registration failed."));
          return;
        }
        setIdentity(username);
        setNotice("Account created. You can sign in now.");
        setMode("login");
      }
    } catch {
      setError("Network error. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="glass rounded-3xl p-7 shadow-[0_30px_80px_-30px_rgb(99_102_241/0.45)] animate-fade-up sm:p-9">
      <h2 className="text-2xl font-semibold tracking-tight text-fg">
        {mode === "login" ? "Welcome back" : "Create your account"}
      </h2>
      <p className="mt-1.5 text-sm text-fg-muted">
        {mode === "login" ? "Sign in to continue to your workspace." : "Start resolving incidents with AI in under a minute."}
      </p>

      <div role="tablist" aria-label="Authentication mode" className="mt-6 grid grid-cols-2 rounded-xl border border-line bg-black/20 p-1">
        {(["login", "register"] as const).map((m) => (
          <button
            key={m}
            role="tab"
            type="button"
            aria-selected={mode === m}
            onClick={() => switchMode(m)}
            className={cn(
              "rounded-lg py-2 text-sm font-medium transition-all",
              mode === m ? "bg-white/10 text-fg shadow-sm" : "text-fg-muted hover:text-fg",
            )}
          >
            {m === "login" ? "Sign in" : "Register"}
          </button>
        ))}
      </div>

      <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate={false}>
        <Field label={mode === "login" ? "Username or email" : "Username"} htmlFor="username">
          <Input
            id="username"
            name="username"
            autoComplete="username"
            required
            minLength={mode === "register" ? 3 : undefined}
            maxLength={254}
            defaultValue={identity}
            key={`u-${mode}-${identity}`}
            placeholder={mode === "login" ? "you@company.com" : "jane.doe"}
          />
        </Field>

        {mode === "register" && (
          <Field label="Work email" htmlFor="email">
            <Input id="email" name="email" type="email" autoComplete="email" required maxLength={254} placeholder="you@company.com" />
          </Field>
        )}

        <Field
          label="Password"
          htmlFor="password"
          hint={mode === "register" ? "At least 8 characters." : undefined}
        >
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            required
            minLength={mode === "register" ? 8 : undefined}
            maxLength={256}
            placeholder="••••••••"
          />
        </Field>

        <div aria-live="polite" className="space-y-2">
          {offline && !error && (
            <p className="flex items-start gap-2 rounded-xl border border-warn/30 bg-warn/10 p-3 text-sm text-warn">
              <ServerCrash className="mt-0.5 size-4 shrink-0" aria-hidden /> The backend is offline. Start it with{" "}
              <code className="font-mono text-xs">python run.py backend</code>.
            </p>
          )}
          {error && (
            <p role="alert" className="flex items-start gap-2 rounded-xl border border-bad/30 bg-bad/10 p-3 text-sm text-bad">
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden /> {error}
            </p>
          )}
          {notice && (
            <p className="flex items-start gap-2 rounded-xl border border-ok/30 bg-ok/10 p-3 text-sm text-ok">
              <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden /> {notice}
            </p>
          )}
        </div>

        <Button type="submit" size="lg" loading={busy} className="w-full">
          {mode === "login" ? "Sign in" : "Create account"}
        </Button>
      </form>
    </div>
  );
}
