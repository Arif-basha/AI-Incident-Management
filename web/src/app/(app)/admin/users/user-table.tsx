"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ShieldCheck, Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { api } from "@/lib/client-api";
import { fmtDate } from "@/lib/format";
import type { ManagedUser, Role } from "@/lib/types";

function UserRow({ user, isSelf }: { user: ManagedUser; isSelf: boolean }) {
  const router = useRouter();
  const [role, setRole] = useState<Role>(user.role);
  const [active, setActive] = useState(user.is_active);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const dirty = role !== user.role || active !== user.is_active;

  async function save() {
    setBusy(true);
    setErr(null);
    try {
      const body: { role?: Role; is_active?: boolean } = {};
      if (role !== user.role) body.role = role;
      if (active !== user.is_active) body.is_active = active;
      await api(`/api/backend/admin/users/${user.id}`, { method: "PATCH", body });
      router.refresh();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Update failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <tr className="border-t border-line align-top">
      <td className="px-5 py-4">
        <div className="flex items-center gap-2">
          <span className="font-medium text-fg">{user.username}</span>
          {isSelf && <Badge tone="brand">You</Badge>}
        </div>
        <p className="mt-0.5 text-xs text-fg-dim">{user.email}</p>
        {err && (
          <p role="alert" className="mt-2 flex items-center gap-1.5 text-xs text-bad">
            <AlertCircle className="size-3.5" aria-hidden /> {err}
          </p>
        )}
      </td>
      <td className="px-5 py-4">
        <label htmlFor={`role-${user.id}`} className="sr-only">
          Role for {user.username}
        </label>
        <Select id={`role-${user.id}`} value={role} onChange={(e) => setRole(e.target.value as Role)} className="w-28">
          <option value="user">User</option>
          <option value="admin">Admin</option>
        </Select>
      </td>
      <td className="px-5 py-4">
        <label className="inline-flex cursor-pointer select-none items-center gap-2 text-sm text-fg-muted">
          <input
            type="checkbox"
            checked={active}
            disabled={isSelf}
            onChange={(e) => setActive(e.target.checked)}
            className="size-4 rounded border-line bg-white/5 accent-brand-500 disabled:opacity-50"
          />
          {active ? "Active" : "Inactive"}
        </label>
      </td>
      <td className="px-5 py-4 tabular-nums text-fg-muted">{user.incident_count ?? 0}</td>
      <td className="whitespace-nowrap px-5 py-4 text-fg-muted">{fmtDate(user.created_at, false)}</td>
      <td className="px-5 py-4 text-right">
        <Button size="sm" loading={busy} disabled={!dirty} onClick={save}>
          Save
        </Button>
      </td>
    </tr>
  );
}

export function UserTable({ users, currentUserId }: { users: ManagedUser[]; currentUserId: number }) {
  if (users.length === 0) {
    return <EmptyState icon={<Users className="size-6" aria-hidden />} title="No users found" />;
  }
  const admins = users.filter((u) => u.role === "admin").length;
  return (
    <div>
      <p className="mb-4 flex items-center gap-2 text-sm text-fg-muted">
        <ShieldCheck className="size-4 text-brand-300" aria-hidden />
        {users.length} users · {admins} admin{admins === 1 ? "" : "s"}
      </p>
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead>
              <tr className="text-xs uppercase tracking-wider text-fg-dim">
                <th scope="col" className="px-5 py-3 font-medium">User</th>
                <th scope="col" className="px-5 py-3 font-medium">Role</th>
                <th scope="col" className="px-5 py-3 font-medium">Status</th>
                <th scope="col" className="px-5 py-3 font-medium">Incidents</th>
                <th scope="col" className="px-5 py-3 font-medium">Joined</th>
                <th scope="col" className="px-5 py-3"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <UserRow key={`${u.id}-${u.role}-${u.is_active}`} user={u} isSelf={u.id === currentUserId} />
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
