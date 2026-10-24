# One-file environment sync

Use the ignored project-root `.env` as the source for new integration settings.
Do not commit it or paste its contents into a chat. The CLI sends each value to
the service that consumes it; it does not copy every secret to every platform.
Local development variables such as `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT`
and `ALLOW_TEST_AUTH` are deliberately excluded from production sync.

1. Put or change a value in the root `.env`. Names and blanks are in
   [`.env.example`](../../.env.example). For OpenAI, either `AI_MODEL_API_KEY`
   or `OPENAI_API_KEY` is accepted, and both map to Railway's
   `AI_MODEL_API_KEY`. Set `AI_MODEL_API_URL` and `AI_MODEL_NAME` alongside it.
2. Run `npm run env:sync` to preview **names only**. Run
   `npm run env:sync -- --apply` to update the hosted services. To sync after
   each file save while this computer is on, keep `npm run env:watch` running.
3. The first Modal sync needs a local login: run `.venv/Scripts/modal.exe setup`
   on Windows (or `.venv/bin/modal setup` on Unix) and complete its browser
   authorization. `npm run setup` installs the pinned Modal CLI. Modal account
   login credentials do not belong in `.env`.

`BAIDU_OCR_WORKER_TOKEN` is entered **once** in `.env`. The sync sends it to
Railway under that name and to the Modal Secret `sak-os-ocr` under the name
`OCR_WORKER_TOKEN`. Optional `HF_TOKEN` and the model's
`BAIDU_OCR_MODEL_REVISION` go only to Modal. `BAIDU_OCR_WORKER_URL` goes only to
Railway after the worker has been deployed. Deploy the scale-to-zero worker
with `.venv/Scripts/modal.exe deploy apps/ocr_worker/modal_app.py` (or the
Unix `.venv/bin/modal` path). The app references `sak-os-ocr`, has one L4
container at most, and stays at zero containers while idle. Set
`BAIDU_OCR_WORKER_URL` to its HTTPS origin, without `/extract`; the CRM adds
that path. The public Baidu model does not need
`HF_TOKEN`; leave that field blank unless model access changes.

For the no-GPU path, set `CPU_OCR_ENABLED=true` and select
`CPU_OCR_LANGUAGES=eng`, `urd`, or `eng+urd` in `.env`, then apply the sync.
This runs on the existing Railway API service. PDFium extracts selectable text
without OCR; Tesseract reads scanned PDF pages and images. Both are bounded to
the existing `BAIDU_OCR_MAX_PAGES` page limit and 7 MB attachment limit.
Blank or failed extraction goes to the integration review queue. The worker
never sends documents to a third-party OCR API. `META_ACCESS_TOKEN` must also
be configured along with `META_GRAPH_API_VERSION` for the approved WhatsApp
pilot before media download can work. The sync rejects CPU OCR activation if
these values or the pilot sender and phone IDs are absent.
Keep `BAIDU_OCR_ENABLED=false` while no GPU worker is deployed.

`VERCEL_API_BASE_URL` in `.env` maps to Vercel's `API_BASE_URL`. The local
`API_BASE_URL` is intentionally excluded because it may point to localhost.
`RAILWAY_AGENT_CHECKPOINT_ENABLED` overrides `AGENT_CHECKPOINT_ENABLED` only
on Railway, allowing local SQLite development while the hosted graph uses
private PostgreSQL checkpoints. Both settings remain in the same ignored `.env`.
Meta's webhook secret, verify token and Workflow dispatch token can be kept in
`.env` for Railway without publishing the Vercel callback. The sync does not
copy them to Vercel until the separate callback publication gate is lifted in
code. Vercel environment edits require a redeployment, which the sync performs
against the existing production build.

The command checks the linked Railway and Vercel project IDs before changes,
validates the resulting Railway settings, stages its variable updates before
redeploying, compares Vercel's production values so unchanged settings do not
cause another deployment, and does not print secret values. It refuses other Asana projects,
SharePoint writes and Meta callback publication. Supervised outbound can be
enabled only for Meta app `1626907418837244`, test phone ID `1380844311777429`,
and the authorised recipient `923181212059`, with the control centre enabled.
`WHATSAPP_PILOT_ADDITIONAL_SENDERS=923406096993` adds the second authorised
test contact without replacing the first. Both inbound processing and outbound
approval/transport enforce the configured recipient list. Meta must also list
the number as a test recipient.
With automatic replies disabled, staff approve each external draft. With
`AGENT_AUTO_REPLY_ENABLED=true`, routine replies and validated knowledge excerpts
can send automatically; unknown and consequential questions create a staff
escalation. Internal legal drafts never queue an external message. See
[automatic replies and RAG](automatic-replies-and-rag.md). Once live OCR is enabled,
changing its shared token also stops for a planned rotation so the two running
services cannot silently diverge.
Railway redeploys from the linked GitHub source so its API Dockerfile remains
the build source after environment edits.

This is a **local** sync, not an always-on cloud connection to the uncommitted
`.env` file. Saving `.env` updates hosted services only while `env:watch` runs;
otherwise run the one-shot sync command. It cannot mint provider API keys or
change settings inside Meta, OpenAI or Hugging Face.

On the current Modal Starter workspace, the image can build but Modal asks for
a payment method before deploying an L4 GPU function. Leave
`BAIDU_OCR_ENABLED=false` and `BAIDU_OCR_WORKER_URL` blank until the worker is
deployed and its `/health` and authenticated `/extract` routes have passed a
synthetic test. Adding a payment method is a user action; the sync does not
perform it.
