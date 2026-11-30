import type { NextRequest } from "next/server";
import { getNeonAuth } from "../../../lib/neon-auth-server";
import { proxyWorkspace } from "../../../lib/workspace-proxy";

type Context = { params: Promise<{ path?: string[] }> };

async function handle(request: NextRequest, { params }: Context) {
  if (process.env.FIRM_WORKSPACES_ENABLED !== "true" || !getNeonAuth()) {
    return Response.json({ detail: "Persistent firm workspaces are unavailable." }, { status: 503 });
  }
  const { path } = await params;
  return proxyWorkspace(request, "/api/workspaces", path || [], "NeonWorkspaceSession");
}

export { handle as GET, handle as POST, handle as PATCH, handle as PUT, handle as DELETE };
