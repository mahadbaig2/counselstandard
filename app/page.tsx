import { redirect } from "next/navigation";
import { getNeonAuth } from "./lib/neon-auth-server";

export const dynamic = "force-dynamic";

export default function RootPage() {
  redirect(getNeonAuth() ? "/demo" : "/overview");
}