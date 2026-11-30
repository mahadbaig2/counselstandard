import type { NextRequest } from "next/server";

const sessionCookie = "__Secure-neon-auth.session_token";

export async function proxyWorkspace(
  request: NextRequest, prefix: string, path: string[], authorization: string,
) {
  const cookie = request.cookies.get(sessionCookie);
  const backend = process.env.API_BASE_URL;
  if (!cookie || !backend) {
    return Response.json({ detail: "Sign in again to open your workspace." }, { status: 401 });
  }
  if (request.method !== "GET" && request.headers.get("origin") !== request.nextUrl.origin) {
    return Response.json({ detail: "Invalid request origin." }, { status: 403 });
  }
  if (path.some((part) => !part || part === "." || part === ".." || part.includes("/") || part.includes("\\"))) {
    return Response.json({ detail: "Invalid request path." }, { status: 400 });
  }
  const suffix = path.length ? "/" + path.map(encodeURIComponent).join("/") : "";
  const url = new URL(prefix + suffix, backend);
  url.search = request.nextUrl.search;
  const headers = new Headers({ Authorization: authorization, Cookie: sessionCookie + "=" + encodeURIComponent(cookie.value) });
  for (const name of ["content-type", "idempotency-key", "x-correlation-id"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const response = await fetch(url, {
    method: request.method, headers,
    body: request.method === "GET" ? undefined : await request.arrayBuffer(),
    cache: "no-store", redirect: "error",
  });
  const responseHeaders = new Headers({
    "Content-Type": response.headers.get("content-type") || "application/json",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
  });
  const disposition = response.headers.get("content-disposition");
  if (disposition?.startsWith("attachment;")) responseHeaders.set("Content-Disposition", disposition);
  return new Response(response.body, { status: response.status, headers: responseHeaders });
}
