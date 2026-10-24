"""Profile onboarding and management-only staff administration."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.db.models import Role, StaffAccount, User, utcnow
from apps.api.db.session import get_db
from apps.api.modules import staff_service as service
from apps.api.routers.crm import get_current_user, require_permission

router = APIRouter(prefix="/api", tags=["staff"])


class ProfileInput(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    timezone: str = Field(default="Asia/Karachi", max_length=100)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Enter your full name.")
        return value.strip()

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Choose a valid timezone.")
        return value


class NewStaff(ProfileInput):
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    role_id: str = Field(min_length=1, max_length=64)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


class StaffAccess(BaseModel):
    role_id: str = Field(min_length=1, max_length=64)
    is_active: bool
    expected_version: int = Field(ge=0)


@router.get("/profile")
async def profile(user=Depends(get_current_user), session: AsyncSession = Depends(get_db)):
    record = await session.get(User, user.id)
    return service.serialize(record, await session.get(StaffAccount, user.id), await session.get(Role, record.role_id))


@router.patch("/profile")
async def update_profile(req: ProfileInput, user=Depends(get_current_user), session: AsyncSession = Depends(get_db)):
    record = await session.get(User, user.id)
    account = await session.get(StaffAccount, user.id)
    record.name = req.name
    if account:
        account.timezone = req.timezone
        account.onboarded_at = account.onboarded_at or utcnow()
        account.version += 1
    service.audit(session, user, "staff_profile_updated", user.id)
    await session.commit()
    return service.serialize(record, account, await session.get(Role, record.role_id))


@router.get("/admin/roles")
async def roles(_user=Depends(require_permission("users:manage")), session: AsyncSession = Depends(get_db)):
    return [{"id": r.id, "name": r.name, "permissions": r.permissions} for r in (await session.scalars(select(Role).order_by(Role.name))).all()]


@router.get("/admin/users")
async def staff(_user=Depends(require_permission("users:manage")), session: AsyncSession = Depends(get_db)):
    rows = (await session.execute(select(User, StaffAccount, Role).outerjoin(StaffAccount, StaffAccount.user_id == User.id).join(Role, Role.id == User.role_id).order_by(User.created_at.desc()))).all()
    return [service.serialize(*row) for row in rows]


@router.post("/admin/users", status_code=201)
async def add_staff(req: NewStaff, idempotency_key: str = Header(min_length=8, max_length=128),
                    user=Depends(require_permission("users:manage")), session: AsyncSession = Depends(get_db)):
    return await service.create_staff(session, user, req.name, req.email, req.role_id, idempotency_key)


@router.post("/admin/users/{user_id}/invite")
async def retry_invitation(user_id: str, user=Depends(require_permission("users:manage"))):
    return await service.provision(user_id, user)


@router.patch("/admin/users/{user_id}")
async def update_access(user_id: str, req: StaffAccess, user=Depends(require_permission("users:manage")),
                        session: AsyncSession = Depends(get_db)):
    # Serialize changes to management membership, including concurrent last-admin changes.
    await session.scalar(select(Role).where(Role.id == "role-management").with_for_update())
    target = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if not target:
        raise HTTPException(404, "Staff account not found.")
    account = await session.get(StaffAccount, user_id)
    if not account:
        raise HTTPException(409, "This legacy fixture is not a provisioned staff account.")
    if account.version != req.expected_version:
        raise HTTPException(409, "This staff record changed. Refresh before saving.")
    new_role = await session.get(Role, req.role_id)
    if not new_role:
        raise HTTPException(400, "Choose an existing role.")
    old_role = await session.get(Role, target.role_id)
    removing_manager = "users:manage" in old_role.permissions and (not req.is_active or "users:manage" not in new_role.permissions)
    if user.id == user_id and removing_manager:
        raise HTTPException(400, "You cannot remove your own management access.")
    if removing_manager:
        managers = (await session.execute(select(User, Role).join(Role).join(StaffAccount, StaffAccount.user_id == User.id).where(User.is_active.is_(True), StaffAccount.status == "ready"))).all()
        if sum("users:manage" in r.permissions for _, r in managers) <= 1:
            raise HTTPException(400, "At least one active manager must remain.")
    before = {"role_id": target.role_id, "is_active": target.is_active}
    target.role_id, target.is_active = req.role_id, req.is_active
    account.version += 1
    service.audit(session, user, "staff_access_updated", user_id, before=before,
                  after={"role_id": target.role_id, "is_active": target.is_active})
    await session.commit()
    # All web/MCP requests re-read is_active and the role. Existing tokens cannot bypass suspension.
    return service.serialize(target, account, new_role)


@router.post("/admin/users/{user_id}/password-reset")
async def reset_staff_password(user_id: str, user=Depends(require_permission("users:manage"))):
    return await service.provision(user_id, user, password_reset=True)
