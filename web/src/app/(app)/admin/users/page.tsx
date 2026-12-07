import type { Metadata } from "next";
import { PageHeader } from "@/components/ui/card";
import { backendData } from "@/lib/backend";
import { requireAdmin } from "@/lib/session";
import type { ManagedUser } from "@/lib/types";
import { UserTable } from "./user-table";

export const metadata: Metadata = { title: "Users" };

export default async function UsersPage() {
  const me = await requireAdmin();
  const users = await backendData<ManagedUser[]>("/admin/users", []);
  return (
    <>
      <PageHeader eyebrow="Administer" title="User management" description="Manage roles and access for everyone on the platform." />
      <UserTable users={users} currentUserId={me.id} />
    </>
  );
}
