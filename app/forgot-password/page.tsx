import { redirect } from "next/navigation";
import { NeonAccountForm } from "../components/neon-account-form";
import { getNeonAuth } from "../lib/neon-auth-server";

export const dynamic = "force-dynamic";

export default async function ForgotPasswordPage() {
  const auth = getNeonAuth();
  if (auth) {
    const { data: session } = await auth.getSession();
    if (session?.user.emailVerified) redirect("/workspaces");
  }
  return <NeonAccountForm initialStep="recover" />;
}
