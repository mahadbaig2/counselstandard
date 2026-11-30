import { redirect } from "next/navigation";
import { getNeonAuth } from "../../lib/neon-auth-server";
import { FirmWorkspace } from "./firm-workspace";

export const dynamic = "force-dynamic";

export default async function FirmWorkspacePage({ params }: { params: Promise<{ firmId: string }> }) {
  const auth = getNeonAuth();
  if (!auth || process.env.FIRM_WORKSPACES_ENABLED !== "true") redirect("/workspaces");
  if (!(await auth.getSession()).data?.user.emailVerified) redirect("/sign-in");
  const { firmId } = await params;
  return <FirmWorkspace key={firmId} firmId={firmId} />;
}
