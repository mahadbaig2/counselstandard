import type { NextRequest } from "next/server";
import { getNeonAuth } from "../../../lib/neon-auth-server";

const sessionCookie = "__Secure-neon-auth.session_token";
type Context = { params: Promise<{ path: string[] }> };

async function handle(request: NextRequest, { params }: Context) {
  const cookie = request.cookies.get(sessionCookie);
  const backend = process.env.API_BASE_URL;
  if (!getNeonAuth() || !cookie || !backend) {
    return Response.json({ detail: "Sign in again to open your workspace." }, { status: 401 });
  }
  if (request.method !== "GET" && request.headers.get("origin") !== request.nextUrl.origin) {
    return Response.json({ detail: "Invalid request origin." }, { status: 403 });
  }
  const { path } = await params;
  if (path.some((part) => !part || part === "." || part === ".." || part.includes("/") || part.includes("\\"))) {
    return Response.json({ detail: "Invalid request path." }, { status: 400 });
  }
  const url = new URL("/api/" + path.map(encodeURIComponent).join("/"), backend);
  url.search = request.nextUrl.search;
  const headers = new Headers({ Authorization: "NeonDemoSession", Cookie: sessionCookie + "=" + encodeURIComponent(cookie.value) });
  for (const name of ["content-type", "idempotency-key", "x-correlation-id"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const response = await fetch(url, {
    method: request.method, headers,
    body: request.method === "GET" ? undefined : await request.arrayBuffer(),
    cache: "no-store", redirect: "error",
  });
  return new Response(response.body, {
    status: response.status,
    headers: { "Content-Type": response.headers.get("content-type") || "application/json", "Cache-Control": "no-store" },
  });
}

export { handle as GET, handle as POST, handle as PATCH };
