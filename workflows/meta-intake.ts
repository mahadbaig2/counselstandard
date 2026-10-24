export async function processMetaMessages(messageIds: string[]) {
  "use workflow";

  for (const messageId of messageIds) {
    await processOneMessage(messageId);
  }
}

async function processOneMessage(messageId: string) {
  "use step";

  const token = process.env.META_WORKFLOW_DISPATCH_TOKEN;
  const base = process.env.API_BASE_URL;
  if (!token || !base) throw new Error("Meta workflow dispatch is not configured");
  const response = await fetch(`${new URL(base).origin}/api/integrations/meta/whatsapp/process-event`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Authorization": `Bearer ${token}` },
    body: JSON.stringify({ message_id: messageId }),
    cache: "no-store",
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok) throw new Error(`Meta event processing returned ${response.status}`);
}
