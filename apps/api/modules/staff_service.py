"""Durable staff provisioning. Provider retries use a reserved Auth UUID."""
import os
import secrets
from datetime import timedelta
from uuid import uuid4
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from apps.api.core.oauth import admin_mapping, project_url
from apps.api.db.models import AuditEvent, Role, StaffAccount, User, utcnow
from apps.api.db.session import AsyncSessionLocal


def web_origin():
    value = os.environ.get("APP_PUBLIC_URL", "https://sak-os.vercel.app").rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.path or parsed.username or parsed.query or parsed.fragment:
        raise HTTPException(503, "The staff application URL is not configured correctly.")
    return value


class AuthProvider:
    async def request(self, method, path, body=None, params=None):
        key = os.environ.get("SUPABASE_SECRET_KEY", "")
        if not key:
            raise HTTPException(503, "User provisioning is unavailable. Contact support.")
        async with httpx.AsyncClient(timeout=20) as client:
            try:
                response = await client.request(method, project_url() + "/auth/v1" + path,
                    headers={"apikey": key, "Authorization": "Bearer " + key}, json=body, params=params)
            except httpx.HTTPError:
                raise HTTPException(503, "Account setup could not reach the sign-in service. Retry setup.")
        return response

    async def ensure_user(self, account, user):
        existing = await self.request("GET", "/admin/users/" + account.auth_user_id)
        if existing.status_code == 404:
            existing = await self.request("POST", "/admin/users", {
                "id": account.auth_user_id, "email": account.normalized_email,
                "password": secrets.token_urlsafe(48), "email_confirm": False,
                "user_metadata": {"full_name": user.name},
            })
        if not existing.is_success:
            raise HTTPException(503, "Account setup is incomplete. Retry setup; if the email is already registered, contact support.")
        data = existing.json()
        if data.get("id") != account.auth_user_id or data.get("email", "").lower() != account.normalized_email:
            raise HTTPException(409, "The sign-in account does not match this staff record.")

    async def invitation(self, account):
        callback = web_origin() + "/onboarding"
        identity = await self.request("GET", "/admin/users/" + account.auth_user_id)
        if not identity.is_success or identity.json().get("email", "").lower() != account.normalized_email:
            raise HTTPException(503, "Cannot verify the invitation recipient. Retry setup.")
        kind = "recovery" if identity.json().get("email_confirmed_at") else "invite"
        response = await self.request("POST", "/recover" if kind == "recovery" else "/invite", {"email": account.normalized_email}, {"redirect_to": callback})
        if response.is_success and (kind == "recovery" or response.json().get("id") == account.auth_user_id):
            return {"delivery": "email_sent", "activation_url": None}
        # SMTP may be unavailable. Always offer a truthful, usable alternative.
        response = await self.request("POST", "/admin/generate_link", {
            "type": kind, "email": account.normalized_email,
        }, {"redirect_to": callback})
        if not response.is_success:
            raise HTTPException(503, "Account created, but the invitation could not be prepared. Retry the invitation.")
        data = response.json()
        identity = data.get("user", data)
        link = urlsplit(data.get("action_link", ""))
        if identity.get("id") != account.auth_user_id or link.scheme != "https" or link.netloc != urlsplit(project_url()).netloc:
            raise HTTPException(503, "The sign-in service returned an invalid invitation.")
        return {"delivery": "link_ready", "activation_url": data["action_link"]}


provider = AuthProvider()


def audit(session, actor, operation, target, before=None, after=None):
    session.add(AuditEvent(actor_id=actor.id, actor_name=actor.name, client_surface="ui",
        operation=operation, entity_type="user", entity_id=target, before_state=before,
        after_state=after, correlation_id=str(uuid4())))


def serialize(user, account, role):
    return {"id": user.id, "name": user.name, "email": user.email,
        "role_id": user.role_id, "role_name": role.name if role else "Unassigned",
        "permissions": role.permissions if role else [], "is_active": user.is_active,
        "is_test": user.is_test, "status": account.status if account else "legacy",
        "delivery": account.delivery if account else None,
        "last_error": account.last_error if account else None,
        "timezone": account.timezone if account else "Asia/Karachi",
        "onboarding_complete": account.onboarded_at is not None if account else True,
        "version": account.version if account else 0}


async def bootstrap_bindings():
    """Import only pre-approved mappings; no email-based automatic access grants."""
    async with AsyncSessionLocal() as session:
        management = await session.get(Role, "role-management")
        if management and "users:manage" not in management.permissions:
            management.permissions = [*management.permissions, "users:manage"]
        for auth_id, user_id in admin_mapping("SUPABASE_STAFF_MAPPING").items():
            user = await session.get(User, user_id)
            if user and not await session.get(StaffAccount, user_id):
                session.add(StaffAccount(user_id=user_id, auth_user_id=auth_id,
                    normalized_email=user.email.lower(), status="ready", onboarded_at=utcnow()))
        await session.commit()


async def provision(user_id, actor, password_reset=False):
    # Never hold a database transaction/row lock during a provider call.
    async with AsyncSessionLocal() as session:
        account = await session.get(StaffAccount, user_id)
        user = await session.get(User, user_id)
        if not account or not user:
            raise HTTPException(404, "Staff account not found.")
        if not user.is_active or (account.onboarded_at and not password_reset):
            raise HTTPException(409, "Invitations are only available for active users awaiting onboarding.")
        now = utcnow()
        claimed = await session.execute(update(StaffAccount).where(StaffAccount.user_id == user_id,
            or_(StaffAccount.provisioning_until.is_(None), StaffAccount.provisioning_until < now))
            .values(provisioning_until=now + timedelta(minutes=2)).execution_options(synchronize_session=False))
        if claimed.rowcount != 1:
            raise HTTPException(409, "Account setup is already running. Refresh in a moment.")
        await session.commit()
    try:
        await provider.ensure_user(account, user)
        async with AsyncSessionLocal() as session:
            saved = await session.get(StaffAccount, user_id)
            saved.status = "ready"
            saved.last_error = None
            await session.commit()
        invitation = await provider.invitation(account)
    except HTTPException as error:
        async with AsyncSessionLocal() as session:
            saved = await session.get(StaffAccount, user_id)
            saved.last_error = str(error.detail)
            saved.delivery = "failed"
            saved.provisioning_until = None
            audit(session, actor, "staff_provisioning_failed", user_id, after={"status": saved.status})
            await session.commit()
        return {"user_id": user_id, "delivery": "failed", "message": str(error.detail), "activation_url": None}
    async with AsyncSessionLocal() as session:
        saved = await session.get(StaffAccount, user_id)
        saved.delivery = invitation["delivery"]
        saved.last_error = None
        saved.provisioning_until = None
        audit(session, actor, "staff_password_reset_prepared" if password_reset else "staff_invitation_prepared", user_id, after={"delivery": saved.delivery})
        await session.commit()
    return {"user_id": user_id, **invitation}


async def create_staff(session, actor, name, email, role_id, request_key):
    existing = await session.scalar(select(StaffAccount).where(StaffAccount.request_key == request_key))
    if existing:
        user = await session.get(User, existing.user_id)
        if (existing.normalized_email, user.name, user.role_id) != (email, name, role_id):
            raise HTTPException(409, "This request was already used for different staff details.")
        if not existing.onboarded_at and existing.delivery in (None, "link_ready", "failed"):
            # The first response may have been lost. Issue a fresh private link;
            # the previous link is never stored or recoverable from the CRM.
            existing_user_id = existing.user_id
            await session.rollback()
            return await provision(existing_user_id, actor)
        return {"user_id": existing.user_id, "delivery": existing.delivery or "pending", "activation_url": None}
    role = await session.get(Role, role_id)
    if not role:
        raise HTTPException(400, "Choose an existing role.")
    if await session.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(409, "A staff record already uses this email. Manage that record instead.")
    user = User(id="usr-" + str(uuid4()), name=name, email=email, role_id=role_id, is_active=True, is_test=False)
    try:
        session.add(user)
        await session.flush()
        session.add(StaffAccount(user_id=user.id, auth_user_id=str(uuid4()), normalized_email=email, request_key=request_key))
        audit(session, actor, "staff_added", user.id, after={"role_id": role_id})
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "This user is already being added. Refresh the user list.")
    return await provision(user.id, actor)
