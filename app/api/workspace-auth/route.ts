import { getNeonAuth } from "../../lib/neon-auth-server";

export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ neon: Boolean(getNeonAuth()) }, { headers: { "Cache-Control": "no-store" } });
}
