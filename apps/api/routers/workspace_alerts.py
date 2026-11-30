"""Durable website, assignment, and intake failure alerts scoped to active firm staff."""

from datetime import timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from apps.api.db.workspace_crm import WorkspaceAlert, WorkspaceAlertReceipt, WorkspaceEnquiry
from apps.api.routers.workspace_crm import Identity, Session, scope

router = APIRouter(prefix="/api/workspaces/{organization_id}/alerts", tags=["firm alerts"])


def visible_alerts(organization_id, user_id):
    return (
        WorkspaceAlert.organization_id == organization_id,
        or_(
            WorkspaceAlert.recipient_id.is_(None),
            and_(
                WorkspaceAlert.recipient_id == user_id,
                WorkspaceEnquiry.assigned_user_id == user_id,
                WorkspaceEnquiry.stage != "closed",
            ),
        ),
    )


def joined_enquiry():
    return and_(
        WorkspaceEnquiry.organization_id == WorkspaceAlert.organization_id,
        WorkspaceEnquiry.id == WorkspaceAlert.enquiry_id,
    )


@router.get("")
async def alerts(organization_id: str, session: Session, identity: Identity,
                 offset: Annotated[int, Query(ge=0)] = 0):
    await scope(session, identity, organization_id, "firm:enquiries:write")
    rows = await session.scalars(select(WorkspaceAlert).outerjoin(
        WorkspaceEnquiry, joined_enquiry(),
    ).outerjoin(WorkspaceAlertReceipt, and_(
        WorkspaceAlertReceipt.organization_id == WorkspaceAlert.organization_id,
        WorkspaceAlertReceipt.alert_id == WorkspaceAlert.id,
        WorkspaceAlertReceipt.user_id == identity.user_id,
    )).where(*visible_alerts(organization_id, identity.user_id), WorkspaceAlertReceipt.user_id.is_(None))
        .order_by(WorkspaceAlert.created_at.desc(), WorkspaceAlert.id).offset(offset).limit(50))
    return [{
        "id": alert.id,
        "kind": alert.kind,
        "enquiry_id": alert.enquiry_id,
        "detail": alert.detail,
        "created_at": alert.created_at.replace(tzinfo=timezone.utc) if alert.created_at.tzinfo is None else alert.created_at,
    } for alert in rows]


@router.patch("/{alert_id}/read")
async def mark_read(organization_id: str, alert_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    visible = await session.scalar(select(WorkspaceAlert.id).outerjoin(WorkspaceEnquiry, joined_enquiry()).where(
        *visible_alerts(organization_id, identity.user_id), WorkspaceAlert.id == alert_id,
    ))
    if visible is None:
        raise HTTPException(404, "Alert not found.")
    insert = postgres_insert if session.bind.dialect.name == "postgresql" else sqlite_insert
    await session.execute(insert(WorkspaceAlertReceipt).values(
        organization_id=organization_id, alert_id=alert_id, user_id=identity.user_id,
    ).on_conflict_do_nothing())
    await session.commit()
    return {"read": True}
