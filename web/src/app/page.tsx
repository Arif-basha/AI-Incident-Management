import { redirect } from "next/navigation";
import { getSession, homeFor } from "@/lib/session";

export default async function Home() {
  const session = await getSession();
  if (session.status === "ok") redirect(homeFor(session.user.role));
  redirect("/login");
}
