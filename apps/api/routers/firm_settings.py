"""Settings for a selected firm, authorized by membership rather than the legacy staff role."""

import re
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import exists, update
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.db.models import FirmMembership, FirmSettingsAudit, Organization, Role
from apps.api.db.session import get_db
from apps.api.routers.crm import CurrentUserContext, firm_context_query, get_current_user

router = APIRouter(prefix="/api/firms", tags=["firm settings"])
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class BusinessHoursSlot(BaseModel):
    open: str
    close: str

    @model_validator(mode="after")
    def validate_times(self):
        if not TIME_RE.fullmatch(self.open) or not TIME_RE.fullmatch(self.close):
            raise ValueError("Use HH:MM 24-hour times.")
        if self.open >= self.close:
            raise ValueError("Opening time must be earlier than closing time.")
        return self


Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class FirmSettingsFields(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    jurisdiction: str = Field(pattern=r"^[A-Z]{2}$")
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    timezone: str = Field(min_length=1, max_length=100)
    locale: str = Field(min_length=2, max_length=35)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    business_hours: dict[Weekday, BusinessHoursSlot | None] = Field(default_factory=dict)
    default_assignee: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("Choose a valid IANA time zone.") from error
        return value

    @field_validator("locale")
    @classmethod
    def valid_locale(cls, value):
        if not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", value):
            raise ValueError("Choose a locale such as en or en-GB.")
        return value


class FirmSettingsInput(FirmSettingsFields):
    settings_version: int = Field(ge=1)


class FirmSettings(BaseModel):
    organization_id: str
    name: str
    jurisdiction: str | None
    currency: str | None
    timezone: str
    locale: str
    country: str | None = None
    business_hours: dict[str, dict[str, str] | None] = Field(default_factory=dict)
    default_assignee: str | None = None
    settings_version: int


async def resolve_settings(session, user, organization_id, for_update=False):
    statement = (
        firm_context_query(user)
        .where(FirmMembership.organization_id == organization_id)
        .join(Role, Role.id == FirmMembership.role_id)
        .with_only_columns(Organization, Role.permissions, maintain_column_froms=True)
    )
    if for_update:
        statement = statement.with_for_update(of=(Organization, FirmMembership))
    result = (await session.execute(statement)).one_or_none()
    if result is None:
        raise HTTPException(404, "Firm not found.")
    return result


def serialize_settings(firm):
    hours = firm.business_hours if isinstance(firm.business_hours, dict) else {}
    return FirmSettings(
        organization_id=firm.id, name=firm.name, jurisdiction=firm.jurisdiction,
        currency=firm.currency, timezone=firm.timezone, locale=firm.locale,
        country=firm.country, business_hours=hours, default_assignee=firm.default_assignee,
        settings_version=firm.settings_version,
    )


@router.get("/{organization_id}/settings", response_model=FirmSettings)
async def read_settings(
    organization_id: str, user: CurrentUserContext = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    firm, _ = await resolve_settings(session, user, organization_id)
    return serialize_settings(firm)


@router.put("/{organization_id}/settings", response_model=FirmSettings)
async def write_settings(
    organization_id: str, update_input: FirmSettingsInput,
    user: CurrentUserContext = Depends(get_current_user), session: AsyncSession = Depends(get_db),
):
    firm, permissions = await resolve_settings(session, user, organization_id, for_update=True)
    if "firm:settings:write" not in (permissions or []):
        raise HTTPException(403, "You do not have permission to change firm settings.")

    before = serialize_settings(firm).model_dump()
    version = update_input.settings_version
    changes = update_input.model_dump(exclude={"settings_version"}, exclude_unset=True)
    result = await session.execute(
        update(Organization).where(
            Organization.id == organization_id, Organization.settings_version == version,
            Organization.suspended_at.is_(None),
            exists().where(
                FirmMembership.organization_id == organization_id, FirmMembership.user_id == user.id,
            ),
        ).values(**changes, settings_version=version + 1).returning(Organization),
        execution_options={"populate_existing": True},
    )
    firm = result.scalar_one_or_none()
    if firm is None:
        raise HTTPException(409, "Firm settings changed. Reload before saving.")
    after = serialize_settings(firm)
    session.add(FirmSettingsAudit(
        organization_id=organization_id, actor_id=user.id,
        before_state=before, after_state=after.model_dump(),
    ))
    await session.commit()
    return after
