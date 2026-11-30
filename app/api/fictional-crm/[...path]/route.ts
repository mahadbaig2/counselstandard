import type { NextRequest } from "next/server";
import { getNeonAuth } from "../../../lib/neon-auth-server";
import { proxyWorkspace } from "../../../lib/workspace-proxy";

type Context = { params: Promise<{ path: string[] }> };

async function handle(request: NextRequest, { params }: Context) {
  if (!getNeonAuth()) {
    return Response.json({ detail: "Sign in again to open your workspace." }, { status: 401 });
  }
  return proxyWorkspace(request, "/api", (await params).path, "NeonDemoSession");
}

export { handle as GET, handle as POST, handle as PATCH };
