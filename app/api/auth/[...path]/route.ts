import type { NextRequest } from "next/server";
import { getNeonAuth } from "../../../lib/neon-auth-server";

type Context = { params: Promise<{ path: string[] }> };

async function handle(request: NextRequest, context: Context) {
  const auth = getNeonAuth();
  if (!auth) return Response.json({ error: "Account access is unavailable." }, { status: 503 });
  const handlers = auth.handler();
  if (request.method === "GET") return handlers.GET(request, context);
  return handlers.POST(request, context);
}

export { handle as GET, handle as POST };
