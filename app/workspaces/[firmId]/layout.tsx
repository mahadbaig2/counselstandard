import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { getNeonAuth } from "../../lib/neon-auth-server";
import { WorkspaceShell } from "./workspace-shell";

export const dynamic = "force-dynamic";

export default async function FirmWorkspaceLayout({
  params,
  children,
}: {
  params: Promise<{ firmId: string }>;
  children: ReactNode;
}) {
  const auth = getNeonAuth();
  if (!auth || process.env.FIRM_WORKSPACES_ENABLED !== "true") redirect("/workspaces");
  const { data: session } = await auth.getSession();
  if (!session?.user.emailVerified) redirect("/sign-in");
  const { firmId } = await params;
  return <WorkspaceShell firmId={firmId}>{children}</WorkspaceShell>;
}
