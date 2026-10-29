"""Authenticated provider status and signed Asana webhook entry point."""

from __future__ import annotations

import hashlib
import hmac
import json
import base64
import time
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import load_settings
from apps.api.db.models import Enquiry, EnquiryDocument, ProviderEvent, ProviderJob, ProviderLink, ProviderWebhook
from apps.api.db.session import get_db
from apps.api.modules.intake_service import (NeedsReview, capture_asana_events,
    process_one_event, process_one_job, request_asana_work, retry_asana_work)
from apps.api.modules.crm_service import record_audit_event
from apps.api.routers.crm import CurrentUserContext, require_permission

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


@router.post("/website/enquiries", status_code=202)
async def receive_website_enquiry(request: Request, session: AsyncSession = Depends(get_db)):
    from pydantic import ValidationError
    from apps.api.modules.website_intake import WebsiteSubmission, receive
    settings = load_settings()
    if not settings.website_intake_enabled:
        raise HTTPException(503, "Website pilot intake is disabled")
    if not settings.website_intake_token or not hmac.compare_digest(
            request.headers.get("authorization", "").encode(), ("Bearer " + settings.website_intake_token).encode()):
        raise HTTPException(401, "Unauthorised website handoff")
    raw = await request.body()
    if len(raw) > 20000:
        raise HTTPException(413, "Submission too large")
    try:
        data = WebsiteSubmission.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422, "Invalid website submission")
    return await receive(session, data, settings)


class AsanaWorkRequest(BaseModel):
    expected_version: int


class MetaEventRequest(BaseModel):
    message_id: str


@router.get("/meta/whatsapp/webhook")
async def verify_meta_whatsapp_webhook(request: Request):
    """Complete Meta's webhook challenge for the configured pilot subscription."""
    settings = load_settings()
    params = request.query_params
    if (not settings.meta_webhook_verify_token or
            params.get("hub.mode") != "subscribe" or
            not hmac.compare_digest(params.get("hub.verify_token", ""), settings.meta_webhook_verify_token)):
        raise HTTPException(403, "Webhook verification failed")
    challenge = params.get("hub.challenge", "")
    if not challenge or len(challenge) > 256:
        raise HTTPException(400, "Invalid webhook challenge")
    return Response(content=challenge, media_type="text/plain")


@router.post("/meta/whatsapp/webhook")
async def receive_meta_whatsapp_webhook(request: Request, session: AsyncSession = Depends(get_db)):
    """Verify Meta, then durably capture only the approved test sender's text."""
    from apps.api.modules.intake_service import capture_whatsapp_messages

    settings = load_settings()
    if not all((settings.provider_sync_enabled, settings.meta_webhook_app_secret,
                settings.whatsapp_pilot_phone_number_id, settings.whatsapp_pilot_sender_wa_id,
                settings.asana_intake_owner_id, settings.intake_first_contact_minutes)):
        raise HTTPException(503, "WhatsApp pilot intake is not configured")
    body = await request.body()
    if len(body) > 65536:
        raise HTTPException(413, "Webhook payload too large")
    signature = request.headers.get("x-hub-signature-256", "")
    expected = "sha256=" + hmac.new(settings.meta_webhook_app_secret.encode(), body,
                                     hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(401, "Invalid Meta webhook signature")
    try:
        payload = json.loads(body)
        if not isinstance(payload, dict) or payload.get("object") != "whatsapp_business_account":
            raise ValueError("Unexpected webhook object")
        entries = payload.get("entry")
        if not isinstance(entries, list) or len(entries) > 20:
            raise ValueError("Invalid webhook entries")
    except (TypeError, ValueError) as exc:
        raise HTTPException(400, "Invalid Meta webhook payload") from exc
    accepted = await capture_whatsapp_messages(session, payload, settings)
    return {"accepted": accepted}


@router.post("/meta/whatsapp/process-event")
async def process_meta_whatsapp_event(body: MetaEventRequest, authorization: str | None = Header(None)):
    """Worker dispatch for Vercel Workflow; the Railway worker remains the fallback."""
    settings = load_settings()
    token = settings.meta_workflow_dispatch_token
    if (not settings.provider_sync_enabled or not token or not authorization or
            not hmac.compare_digest(authorization, "Bearer " + token)):
        raise HTTPException(401, "Unauthorised workflow dispatch")
    if not body.message_id.startswith("wamid.") or len(body.message_id) > 150:
        raise HTTPException(400, "Invalid message ID")
    return {"processed": await process_one_event(settings, body.message_id)}


@router.post("/enquiries/{enquiry_id}/asana-work", status_code=202)
async def create_asana_work(
    enquiry_id: str,
    body: AsanaWorkRequest,
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:write")),
):
    from apps.api.modules.crm_service import RecordNotFoundError, StaleUpdateError
    try:
        return await request_asana_work(session, enquiry_id, load_settings(), user.id,
                                        user.name, "ui", str(uuid.uuid4()), body.expected_version)
    except RecordNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except NeedsReview as exc:
        raise HTTPException(400, str(exc)) from exc
    except StaleUpdateError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/enquiries/{enquiry_id}/asana-work/retry")
async def retry_enquiry_asana_work(
    enquiry_id: str,
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:write")),
):
    from apps.api.modules.crm_service import RecordNotFoundError
    try:
        return await retry_asana_work(session, enquiry_id, user.id, user.name, "ui", str(uuid.uuid4()))
    except RecordNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except NeedsReview as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/composio/webhook")
async def composio_webhook(request: Request, session: AsyncSession = Depends(get_db)):
    """Accept only a recent, signed event from the configured Asana trigger."""
    settings = load_settings()
    if not all((settings.provider_sync_enabled, settings.composio_webhook_secret,
                settings.composio_asana_trigger_slug, settings.composio_asana_account_id,
                settings.asana_intake_project_gid)):
        raise HTTPException(503, "Composio intake is not enabled")
    body = await request.body()
    if len(body) > 131072:
        raise HTTPException(413, "Webhook payload too large")
    webhook_id = request.headers.get("webhook-id", "")
    timestamp = request.headers.get("webhook-timestamp", "")
    signature = request.headers.get("webhook-signature", "")
    try:
        if not webhook_id or abs(time.time() - int(timestamp)) > 300:
            raise ValueError("Invalid webhook timestamp")
        version, received = signature.split(",", 1)
        if version != "v1":
            raise ValueError("Invalid webhook version")
        signed = webhook_id.encode() + b"." + timestamp.encode() + b"." + body
        expected = base64.b64encode(hmac.new(
            settings.composio_webhook_secret.encode(), signed, hashlib.sha256).digest()).decode()
        if not hmac.compare_digest(expected, received):
            raise ValueError("Invalid webhook signature")
    except (ValueError, TypeError):
        raise HTTPException(401, "Invalid webhook signature or timestamp")
    try:
        payload = json.loads(body)
        metadata = payload["metadata"]
        data = payload["data"]
        if (payload["type"] != "composio.trigger.message" or
                metadata["connected_account_id"] != settings.composio_asana_account_id or
                metadata["trigger_slug"] != settings.composio_asana_trigger_slug or
                not isinstance(data, dict)):
            raise ValueError("Unexpected trigger")
        if data.get("project_gid") != settings.asana_intake_project_gid:
            # Composio can deliver workspace events for projects outside this pilot.
            # Acknowledge without retrying; never fetch or import their tasks.
            return {"accepted": 0}
        task = data.get("task")
        gid = data.get("task_gid") or (task.get("gid") if isinstance(task, dict) else None)
        if not isinstance(gid, str) or not gid.isdigit():
            raise ValueError("Trigger has no task GID")
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Unsupported Composio trigger payload")
    event = {"resource": {"gid": gid, "resource_type": "task"},
             "action": "added", "created_at": payload.get("timestamp"),
             "composio_message_id": payload.get("id")}
    accepted = await capture_asana_events(session, [event], settings.asana_intake_project_gid)
    return {"accepted": accepted}


@router.post("/asana/webhook/{route_token}")
async def asana_webhook(
    route_token: str,
    request: Request,
    x_hook_secret: str | None = Header(None, alias="X-Hook-Secret"),
    x_hook_signature: str | None = Header(None, alias="X-Hook-Signature"),
    session: AsyncSession = Depends(get_db),
):
    settings = load_settings()
    if settings.composio_webhook_secret:
        raise HTTPException(410, "Direct Asana webhooks are retired")
    if not settings.provider_sync_enabled or not settings.asana_intake_project_gid or not settings.asana_webhook_route_token:
        raise HTTPException(503, "Asana intake is not enabled")
    if not hmac.compare_digest(route_token, settings.asana_webhook_route_token):
        raise HTTPException(404, "Not found")
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 131072:
        raise HTTPException(413, "Webhook payload too large")
    body = await request.body()
    if len(body) > 131072:
        raise HTTPException(413, "Webhook payload too large")
    project_gid = settings.asana_intake_project_gid
    subscription = await session.get(ProviderWebhook, ("asana", project_gid))
    if x_hook_secret:
        if subscription:
            if hmac.compare_digest(subscription.secret, x_hook_secret):
                return Response(status_code=200, headers={"X-Hook-Secret": x_hook_secret})
            raise HTTPException(409, "Webhook already established")
        if len(x_hook_secret) > 255:
            raise HTTPException(400, "Invalid handshake")
        session.add(ProviderWebhook(provider="asana", project_id=project_gid, secret=x_hook_secret))
        await session.commit()
        return Response(status_code=200, headers={"X-Hook-Secret": x_hook_secret})
    if not subscription or not x_hook_signature:
        raise HTTPException(401, "Missing webhook signature")
    expected = hmac.new(subscription.secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, x_hook_signature):
        raise HTTPException(401, "Invalid webhook signature")
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise HTTPException(400, "Invalid JSON") from exc
    events = payload.get("events") if isinstance(payload, dict) else None
    if not isinstance(events, list) or len(events) > 200:
        raise HTTPException(400, "Invalid event list")
    accepted = await capture_asana_events(session, events, project_gid)
    return {"accepted": accepted}


def _clean_err(raw: str | None) -> tuple[str | None, str | None]:
    if not raw:
        return None, None
    if "||" in raw:
        s, t = raw.split("||", 1)
        return s.strip(), t.strip()
    return raw, None


@router.get("/enquiries/{enquiry_id}")
async def enquiry_integrations(
    enquiry_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    from apps.api.modules.crm_service import get_enquiry_by_id, RecordNotFoundError
    try:
        enquiry = await get_enquiry_by_id(session, enquiry_id)
    except RecordNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    links = (await session.execute(select(ProviderLink).where(ProviderLink.enquiry_id == enquiry.id))).scalars().all()
    jobs = (await session.execute(select(ProviderJob).where(ProviderJob.enquiry_id == enquiry.id))).scalars().all()
    documents = (await session.execute(select(EnquiryDocument).where(EnquiryDocument.enquiry_id == enquiry.id))).scalars().all()
    return {
        "links": [{"provider": x.provider, "resource_type": x.resource_type, "external_id": x.external_id,
                   "web_url": x.web_url, "sync_state": x.sync_state, "snapshot": x.snapshot or {},
                   "last_error": _clean_err(x.last_error)[0], "last_synced_at": x.last_synced_at.isoformat() if x.last_synced_at else None}
                  for x in links],
        "jobs": [{"id": x.id, "provider": x.provider, "operation": x.operation, "state": x.state,
                  "attempts": x.attempts, "last_error": _clean_err(x.last_error)[0],
                  "technical_error": _clean_err(x.last_error)[1]} for x in jobs],
        "documents": [{"id": x.id, "file_name": x.file_name, "state": x.state,
                       "sharepoint_web_url": x.sharepoint_web_url, "last_error": _clean_err(x.last_error)[0],
                       "technical_error": _clean_err(x.last_error)[1]} for x in documents],
    }


@router.get("/queue")
async def integration_queue(
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("metrics:read")),
):
    events = (await session.execute(select(ProviderEvent).where(ProviderEvent.state.in_(["review", "blocked", "failed"]))
              .order_by(ProviderEvent.created_at.desc()).limit(100))).scalars().all()
    jobs_rows = (await session.execute(
        select(ProviderJob, Enquiry.display_id)
        .outerjoin(Enquiry, ProviderJob.enquiry_id == Enquiry.id)
        .where(ProviderJob.state.in_(["review", "blocked", "failed"]))
        .order_by(ProviderJob.created_at.desc()).limit(100)
    )).all()
    return {
        "events": [{"id": x.id, "provider": x.provider, "resource_id": x.resource_id,
                    "state": x.state, "attempts": x.attempts, "last_error": _clean_err(x.last_error)[0],
                    "technical_error": _clean_err(x.last_error)[1]} for x in events],
        "jobs": [{"id": x.id, "provider": x.provider,
                  "operation": "SharePoint upload" if x.provider == "sharepoint" and x.operation == "upload_file" else x.operation,
                  "raw_operation": x.operation,
                  "enquiry_id": x.enquiry_id, "enquiry_reference": disp_id or x.enquiry_id,
                  "state": x.state, "attempts": x.attempts,
                  "last_error": _clean_err(x.last_error)[0],
                  "technical_error": _clean_err(x.last_error)[1]} for x, disp_id in jobs_rows],
    }


@router.post("/retry/{kind}/{item_id}")
async def retry_integration(
    kind: str,
    item_id: str,
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("metrics:read")),
):
    model = {"event": ProviderEvent, "job": ProviderJob}.get(kind)
    if not model:
        raise HTTPException(404, "Unknown queue type")
    row = await session.get(model, item_id)
    if not row or row.state not in {"review", "blocked", "failed"}:
        raise HTTPException(404, "Retryable item not found")
    before = {"state": row.state, "attempts": row.attempts, "last_error": row.last_error}
    row.state = "pending"
    row.next_attempt_at = None
    row.last_error = None
    await record_audit_event(session, user.id, user.name, "ui", "retry_provider_work",
                             f"provider_{kind}", row.id, before,
                             {"state": row.state, "attempts": row.attempts}, str(uuid.uuid4()))
    await session.commit()
    return {"id": row.id, "state": row.state}


@router.post("/process-once")
async def process_once(
    user: CurrentUserContext = Depends(require_permission("metrics:read")),
    session: AsyncSession = Depends(get_db),
):
    settings = load_settings()
    if not settings.provider_sync_enabled:
        raise HTTPException(503, "Provider sync is disabled")
    result = {"event_processed": await process_one_event(settings), "job_processed": await process_one_job(settings)}
    await record_audit_event(session, user.id, user.name, "ui", "process_provider_work",
                             "provider_queue", "asana-intake", None, result, str(uuid.uuid4()))
    await session.commit()
    return result
