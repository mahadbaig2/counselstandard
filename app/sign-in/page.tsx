import { redirect } from "next/navigation";
import { NeonAccountForm } from "../components/neon-account-form";
import { getNeonAuth } from "../lib/neon-auth-server";
import LegacySignIn from "./legacy-sign-in";

export const dynamic = "force-dynamic";

export default async function SignInPage() {
  const auth = getNeonAuth();
  if (!auth) return <LegacySignIn />;
  const { data: session } = await auth.getSession();
  if (session?.user.emailVerified) redirect("/workspaces");
  return <NeonAccountForm />;
}