"""Opt-in staff Web Push; notifications contain no client or document details."""
import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from apps.api.core.config import load_settings
from apps.api.db.session import AsyncSessionLocal, get_db
from apps.api.db.models import PushSubscription, ConversationMessage, Conversation, User, Role
from apps.api.routers.crm import require_permission

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

class Subscription(BaseModel):
    endpoint: str = Field(max_length=2048)
    keys: dict[str, str]

def validate_subscription(value):
    url = urlsplit(value.endpoint)
    host = url.hostname or ""
    allowed = host in {"fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com"} or host.endswith(".notify.windows.com")
    if not allowed or url.scheme != "https" or url.port not in (None, 443) or url.username or url.password or url.fragment:
        raise HTTPException(400, "Unsupported push service")
    if set(value.keys) != {"p256dh", "auth"} or any(not 10 <= len(v) <= 200 for v in value.keys.values()):
        raise HTTPException(400, "Invalid subscription keys")
    return hashlib.sha256(value.endpoint.encode()).hexdigest()

@router.get("/config")
async def config(user=Depends(require_permission("enquiries:read"))):
    s = load_settings()
    return {"enabled": bool(s.push_enabled and s.push_vapid_private_key and s.push_vapid_public_key), "public_key": s.push_vapid_public_key}

@router.post("/subscription")
async def subscribe(value: Subscription, user=Depends(require_permission("enquiries:read")), db=Depends(get_db)):
    if not load_settings().push_enabled:
        raise HTTPException(503, "Notifications are not enabled")
    key = validate_subscription(value)
    row = await db.get(PushSubscription, key)
    if not row:
        row = PushSubscription(id=key, user_id=user.id, subscription=value.model_dump())
        db.add(row)
    else:
        row.user_id, row.subscription = user.id, value.model_dump()
        row.last_checked_at = datetime.now(timezone.utc)
    await db.commit()
    return {"enabled": True}

@router.delete("/subscription")
async def unsubscribe(value: Subscription, user=Depends(require_permission("enquiries:read")), db=Depends(get_db)):
    row = await db.get(PushSubscription, validate_subscription(value))
    if row and row.user_id == user.id:
        await db.delete(row)
        await db.commit()
    return {"enabled": False}

async def send_pending(settings):
    from pywebpush import webpush, WebPushException
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(PushSubscription, User, Role).join(User, User.id == PushSubscription.user_id)
            .join(Role, Role.id == User.role_id))).all()
        for sub, user, role in rows:
            if not user.is_active or "enquiries:read" not in (role.permissions or []):
                continue
            checked = datetime.now(timezone.utc)
            message = await db.scalar(select(ConversationMessage).join(Conversation).where(
                Conversation.archived_at.is_(None), ConversationMessage.direction == "inbound",
                ConversationMessage.created_at > sub.last_checked_at,
                ConversationMessage.created_at <= checked).order_by(ConversationMessage.created_at.desc()).limit(1))
            if message:
                try:
                    await asyncio.to_thread(webpush, subscription_info=sub.subscription,
                        data=json.dumps({"title": "New WhatsApp enquiry activity", "body": "Open Counsel Standard to view new messages.", "tag": message.id}),
                        vapid_private_key=settings.push_vapid_private_key,
                        vapid_claims={"sub": settings.push_vapid_subject}, timeout=10)
                except WebPushException as exc:
                    if exc.response is not None and exc.response.status_code in {404, 410}:
                        await db.delete(sub)
                        await db.commit()
                    continue
            sub.last_checked_at = checked
            await db.commit()

async def worker(settings):
    while True:
        try:
            await send_pending(settings)
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger(__name__).warning("Push notification delivery unavailable; will retry")
        await asyncio.sleep(10)
