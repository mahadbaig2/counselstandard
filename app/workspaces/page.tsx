import Link from "next/link";
import { redirect } from "next/navigation";
import { getNeonAuth } from "../lib/neon-auth-server";
import { FirmOnboarding } from "./firm-onboarding";

export const dynamic = "force-dynamic";

export default async function WorkspacesPage() {
  const auth = getNeonAuth();
  if (!auth || process.env.FIRM_WORKSPACES_ENABLED !== "true") {
    return <main className="auth-shell"><section className="auth-card">
      <h1>Firm onboarding is unavailable</h1>
      <p>The fictional CRM is open for evaluation.</p>
      <Link href="/overview">Open the fictional CRM</Link>
    </section></main>;
  }
  const { data: session } = await auth.getSession();
  if (!session?.user.emailVerified) redirect("/sign-in");
  return <FirmOnboarding />;
}
