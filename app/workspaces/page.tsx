import Link from "next/link";
import { redirect } from "next/navigation";
import { getNeonAuth } from "../lib/neon-auth-server";
import { FirmOnboarding } from "./firm-onboarding";

export const dynamic = "force-dynamic";

export default async function WorkspacesPage() {
  const auth = getNeonAuth();
  if (!auth || process.env.FIRM_WORKSPACES_ENABLED !== "true") {
    return (
      <main className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
        <section className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 shadow-xs space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Counsel Standard</p>
          <h1 className="text-xl font-semibold text-slate-900">Workspaces are currently unavailable</h1>
          <p className="text-sm text-slate-600">
            Authentication or workspace configuration is incomplete for this environment. Please contact your administrator.
          </p>
          <Link href="/sign-in" className="inline-block text-sm font-medium text-slate-900 underline">
            Go to sign in
          </Link>
        </section>
      </main>
    );
  }
  const { data: session } = await auth.getSession();
  if (!session?.user.emailVerified) redirect("/sign-in");
  return <FirmOnboarding />;
}
