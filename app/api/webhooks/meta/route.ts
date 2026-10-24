import { createHmac, timingSafeEqual } from "node:crypto";
import { start } from "workflow/api";
import { processMetaMessages } from "../../../../workflows/meta-intake";

export const runtime = "nodejs";

const maxBodyBytes = 65_536;

function configured() {
  return process.env.META_VERCEL_WEBHOOK_ENABLED === "true";
}

function backendOrigin() {
  const value = process.env.API_BASE_URL;
  if (!value) throw new Error("API_BASE_URL is required for Meta webhook forwarding");
  const url = new URL(value);
  if (url.protocol !== "https:" || url.username || url.password || url.pathname !== "/" || url.search || url.hash) {
    throw new Error("API_BASE_URL must be an HTTPS origin");
  }
  return url.origin;
}

export async function GET(request: Request) {
  if (!configured()) return new Response("Webhook not enabled", { status: 503 });
  const token = process.env.META_WEBHOOK_VERIFY_TOKEN;
  const params = new URL(request.url).searchParams;
  if (!token || params.get("hub.mode") !== "subscribe" || params.get("hub.verify_token") !== token) {
    return new Response("Webhook verification failed", { status: 403 });
  }
  const challenge = params.get("hub.challenge") ?? "";
  if (!challenge || challenge.length > 256) return new Response("Invalid challenge", { status: 400 });
  return new Response(challenge, { headers: { "Content-Type": "text/plain" } });
}

export async function POST(request: Request) {
  if (!configured()) return new Response("Webhook not enabled", { status: 503 });
  const secret = process.env.META_WEBHOOK_APP_SECRET;
  if (!secret) return new Response("Webhook not configured", { status: 503 });
  const body = Buffer.from(await request.arrayBuffer());
  if (body.length > maxBodyBytes) return new Response("Payload too large", { status: 413 });
  const supplied = request.headers.get("x-hub-signature-256") ?? "";
  const expected = `sha256=${createHmac("sha256", secret).update(body).digest("hex")}`;
  const actualBytes = Buffer.from(supplied);
  const expectedBytes = Buffer.from(expected);
  if (actualBytes.length !== expectedBytes.length || !timingSafeEqual(actualBytes, expectedBytes)) {
    return new Response("Invalid signature", { status: 401 });
  }
  let payload: unknown;
  try {
    payload = JSON.parse(body.toString("utf8"));
  } catch {
    return new Response("Invalid JSON", { status: 400 });
  }
  if (!payload || typeof payload !== "object" || (payload as { object?: unknown }).object !== "whatsapp_business_account") {
    return new Response("Invalid webhook object", { status: 400 });
  }
  let response: Response;
  try {
    response = await fetch(`${backendOrigin()}/api/integrations/meta/whatsapp/webhook`, {
      method: "POST",
      body,
      headers: { "Content-Type": "application/json", "X-Hub-Signature-256": supplied },
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
  } catch {
    return new Response("Backend capture unavailable", { status: 503 });
  }
  if (!response.ok) return new Response("Backend capture failed", { status: 503 });
  const result = await response.json().catch(() => null);
  if (process.env.META_WORKFLOW_ENABLED === "true" && result?.accepted > 0) {
    const ids = extractMessageIds(payload);
    if (ids.length) {
      try {
        await start(processMetaMessages, [ids]);
      } catch {
        // The Railway database queue has already committed the event. Its worker recovers it.
      }
    }
  }
  return Response.json({ accepted: result?.accepted ?? 0 });
}

function extractMessageIds(payload: unknown): string[] {
  const ids = new Set<string>();
  const entries = (payload as { entry?: unknown }).entry;
  if (!Array.isArray(entries)) return [];
  for (const entry of entries.slice(0, 20)) {
    for (const change of (Array.isArray(entry?.changes) ? entry.changes : []).slice(0, 50)) {
      if (change?.field !== "messages") continue;
      for (const message of (Array.isArray(change?.value?.messages) ? change.value.messages : []).slice(0, 50)) {
        if (typeof message?.id === "string" && /^wamid\.[A-Za-z0-9._-]{1,140}$/.test(message.id)) ids.add(message.id);
      }
    }
  }
  return [...ids].slice(0, 50);
}
