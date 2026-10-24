> Update: automatic routine replies and Supabase vector retrieval are described in
> [the current runbook](automatic-replies-and-rag.md). The approval-only behavior
> below applies when `AGENT_AUTO_REPLY_ENABLED=false`.

# WhatsApp agent-control pilot

## Activation update — 17 October 2026

The Stitch dashboard, intake styling, enquiry dossier styling and separate
WhatsApp inbox now read CRM data. The management dashboard separates live and
synthetic metrics and shows configuration status without inventing delivery,
uptime or confidence figures. It refreshes every 30 seconds.

All five named LangGraph specialist nodes and the supervisor have been exercised
with the configured model using synthetic prompts. PostgreSQL checkpoint
write/read/delete was verified in the private schema. Railway has routing,
checkpoints, CPU OCR and supervised pilot outbound enabled. Local development
retains SQLite and disables local checkpoints; the root environment's
`RAILWAY_AGENT_CHECKPOINT_ENABLED` controls hosted memory.

The supervisor requires review for every draft. Refusal and casework drafts use
an internal-review decision that never queues WhatsApp, even for legacy drafts.
The other specialists can prepare external-message proposals; only explicit
staff approval queues a send to the single configured test recipient.

The replacement temporary Meta token was verified against the configured test
phone. Temporary tokens still expire and must be renewed in the ignored `.env`.
Baidu GPU OCR remains unavailable until a GPU worker is deployed; CPU OCR is
the active no-GPU route. SharePoint writes and changes outside the Asana test
project remain excluded. The Meta app has not been published by this release.

The sections below describe the underlying implementation and original rollout.

This release adds an isolated, synthetic-only WhatsApp path. It does not publish
the SAK OS Meta app, change an existing Meta callback, send a message, or write
to SharePoint. The Railway callback remains available. The optional Vercel
callback is `/api/webhooks/meta`; both paths capture into the same PostgreSQL
provider-event queue, and the Railway worker remains the recovery path. The
Vercel Workflow only dispatches committed message IDs to that worker.

## What is implemented

- Signed Meta webhook challenge and event capture with message-ID deduplication.
  Only the configured pilot phone and sender enter the synthetic intake flow.
- CRM conversation timeline, staff inbox, specialist-run activity and management
  approval queue. These tables are backend-only with RLS enabled.
- Direct Meta outbound for a **manually approved** draft to the exact pilot
  recipient. The send is marked before calling Meta; an ambiguous response stops
  for review instead of automatically sending again. Delivery events update the
  timeline.
- LangGraph routing to reception, refusal, CRM, knowledge and casework drafting,
  followed by a supervisor node that requires staff approval. The model adapter
  accepts a configured OpenAI-compatible HTTPS chat-completions endpoint. No
  provider or model credentials are selected in the repository.
- `baidu/Unlimited-OCR` on an isolated GPU worker for supported WhatsApp images
  and PDFs. Extracted text and a source
  document hash are stored with the synthetic enquiry; the file is not uploaded
  to SharePoint. PDF processing is bounded by `BAIDU_OCR_MAX_PAGES`.

The current graph has no model-side tools that can mutate CRM, Asana or
SharePoint. When `AGENT_CHECKPOINT_ENABLED=true`, LangGraph checkpoints each
conversation in the private `agent_private` PostgreSQL schema. Provider events,
jobs, runs and approvals are also persisted in the CRM database. Approval
resumption is managed by the CRM queue rather than a LangGraph interrupt.
The staff control centre can import an explicitly allowlisted SharePoint
`.txt` or `.md` file through Composio, but its contents remain a draft until
management approves them. A changed source returns to draft. Agents receive
only matching approved text, with its source path. PDF and DOCX knowledge
sources are not accepted by this path. The knowledge specialist asks staff for
an approved answer when no matching source is available.

Staff can take over a synthetic conversation in the inbox. Incoming messages
continue to be recorded, while new agent drafts are paused until the owner or
management releases it. Legal casework remains an internal draft for a lawyer;
no agent publishes legal advice or changes a case outcome.

## Configuration and activation

Deploy the additive agent-control and approved-knowledge migrations in
`supabase/migrations/`. The linked pilot database received them on 16 October
2026; apply them to any other database before using the control centre. Verify
RLS remains enabled and browser `anon`/`authenticated` roles cannot read them.

All flags default to `false`. Set variables in their owning service's secure
environment, never in `NEXT_PUBLIC_*` or a committed `.env` file.

| Feature | Service | Variables and gate |
| --- | --- | --- |
| Staff control centre | Railway | `AGENT_CONTROL_ENABLED=true`, after schema deployment |
| Specialist drafts | Railway | `AGENT_ROUTING_ENABLED=true`, plus `AI_MODEL_API_URL`, `AI_MODEL_API_KEY`, `AI_MODEL_NAME`; requires the control centre |
| Free document OCR | Railway | `CPU_OCR_ENABLED=true`, optional `CPU_OCR_LANGUAGES=eng` or `eng+urd`; reads selectable PDF text with PDFium and runs Tesseract on scans; requires the control centre and Meta media access for WhatsApp attachments |
| Optional Baidu escalation | Railway | `BAIDU_OCR_ENABLED=true`, plus `BAIDU_OCR_WORKER_URL`, `BAIDU_OCR_WORKER_TOKEN`; requires a separately deployed GPU worker |
| OCR model worker | GPU host | `OCR_WORKER_TOKEN`, `BAIDU_OCR_MODEL_REVISION`, optional `HF_TOKEN`; runs `apps.ocr_worker.server:app` using `apps/ocr_worker/requirements.txt` |
| LangGraph checkpoints | Railway | `AGENT_CHECKPOINT_ENABLED=true`; requires agent routing and the private schema migration |
| Approved knowledge | Railway | `KNOWLEDGE_SHAREPOINT_PATHS` is a JSON array of exact `.txt`/`.md` paths; requires the existing Composio SharePoint connection. Management imports and approves each source in Operations. |
| Direct outbound | Railway | `META_OUTBOUND_ENABLED=true`, plus `META_GRAPH_API_VERSION`, `META_ACCESS_TOKEN`, `WHATSAPP_PILOT_PHONE_NUMBER_ID`, `WHATSAPP_PILOT_SENDER_WA_ID`; requires the control centre and staff approval |
| Vercel callback | Vercel | `META_VERCEL_WEBHOOK_ENABLED=true`, `META_WEBHOOK_APP_SECRET`, `META_WEBHOOK_VERIFY_TOKEN`, `API_BASE_URL`; enable only during deliberate Meta callback cutover |
| Workflow acceleration | Vercel and Railway | `META_WORKFLOW_ENABLED=true` on Vercel, identical `META_WORKFLOW_DISPATCH_TOKEN` in both services; the Railway worker still retries independently |

`META_WEBHOOK_APP_SECRET`, the pilot phone ID, sender ID, owner and intake target
must also remain configured on Railway for the existing capture path. Keep
`PROVIDER_SYNC_ENABLED` and the existing Composio account settings intact. The
current pilot project remains Asana project `1219479760596050`; do not point
this flow to another project. Keep `SHAREPOINT_SYNC_ENABLED=false` while the
instruction against SharePoint writes remains in effect. The pilot sender is
the only permitted outbound recipient.

## Acceptance sequence

1. Deploy API and frontend with all new flags off. Check Railway and Vercel
   `/health`, staff sign-in and the existing Asana test-project intake. Confirm
   that the published Meta callback has not changed.
2. Enable only `AGENT_CONTROL_ENABLED` on Railway. Open Operations as a staff
   user and confirm the inbox and counters load. No messaging occurs.
3. Configure the model endpoint in Railway and deploy the pinned Baidu model
   on a CUDA GPU host. Set the worker URL and matching token in Railway, then
   enable their separate flags. Send signed **synthetic** webhook events
   for the approved pilot sender. Confirm one conversation, OCR text where
   applicable, one run per event and a pending approval. Test duplicates,
   retry and failed-job visibility.
4. Confirm the intended Meta app and pilot number, then separately enable
   outbound. A manager must review a draft and choose “Approve and queue
   send.” Verify the resulting Meta message ID and delivery status. Only the
   approved pilot recipient may receive this test. If the outcome is uncertain,
   inspect Meta's message status before retrying.
5. Only after publication and callback approval, place the same webhook secret
   and verify token in Vercel, enable its callback and Workflow, then register
   `/api/webhooks/meta` on the separate SAK OS Meta app. Check signature
   rejection, challenge response, deduplication, Railway capture, worker
   recovery and monitoring. Do not replace the existing ngrok callback on its
   other Meta app.

The final publication, production number, model provider credentials, Baidu
GPU worker deployment and callback registration are manual gates. The worker
loads the [Baidu Unlimited-OCR model](https://huggingface.co/baidu/Unlimited-OCR)
with `AutoProcessor` and `AutoModel`; Railway does not download model weights.
Pin `BAIDU_OCR_MODEL_REVISION` to a reviewed Hugging Face commit before running
the worker, because model loading executes repository code.
Until those are
completed, the control centre is a deployable pilot, not a live autonomous
WhatsApp service.

Use Meta app `1626907418837244` (“SAK OS Intake Pilot”) when the separate
callback is registered. Set `META_APP_ID` in its environment for operational
reference. Do not alter the other Meta app's existing ngrok callback.
