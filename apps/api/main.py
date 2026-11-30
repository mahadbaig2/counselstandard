"""
Counsel Standard API and Services Entry Point
Provides REST endpoints, lifecycle startup database initialization, and Remote MCP gateway.
"""

from dotenv import load_dotenv
load_dotenv()  # Load .env before any settings are read

import asyncio
import os
import logging
import time
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from apps.api.core.config import load_settings
from apps.api.db.init_db import init_db
from apps.api.core.demo_workspace import authorize_demo, demo_database
from apps.api.routers.crm import router as crm_router
from apps.api.routers.firm_settings import router as firm_settings_router
from apps.api.routers.workspaces import router as workspaces_router
from apps.api.routers.workspace_crm import router as workspace_crm_router
from apps.api.routers.workspace_crm_details import router as workspace_crm_details_router
from apps.api.routers.workspace_data_ops import router as workspace_data_ops_router
from apps.api.routers.workspace_team import router as workspace_team_router
from apps.api.routers.workspace_ai import router as workspace_ai_router
from apps.api.routers.workspace_alerts import router as workspace_alerts_router
from apps.api.routers.workspace_config import router as workspace_config_router
from apps.api.routers.workspace_documents import router as workspace_documents_router
from apps.api.routers.workspace_followup import router as workspace_followup_router
from apps.api.routers.workspace_integrations import router as workspace_integrations_router
from apps.api.routers.workspace_knowledge import router as workspace_knowledge_router
from apps.api.routers.workspace_operations import router as workspace_operations_router
from apps.api.routers.workspace_ops_billing import operator_router as workspace_operator_router, router as workspace_ops_billing_router
from apps.api.routers.workspace_website import router as workspace_website_router
from apps.api.routers.workspace_whatsapp import router as workspace_whatsapp_router, webhook_router as workspace_whatsapp_webhook_router
from apps.api.db.session import engine
from apps.mcp.server import router as mcp_router
from apps.api.core.oauth import router as oauth_router
from apps.api.routers.staff import router as staff_router
from apps.api.routers.integrations import router as integrations_router
from apps.api.routers.agent_control import router as agent_control_router
from apps.api.modules.intake_service import (process_one_event, process_one_job,
    reconcile_asana_project, reconcile_asana_work, enqueue_automatic_asana_work)
from apps.api.modules.staff_service import bootstrap_bindings

settings = load_settings()
logger = logging.getLogger(__name__)


async def provider_worker(message_lane: bool = False):
    # Keep reconciliation API latency off the message-processing critical path.
    while True:
        try:
            event_work = await process_one_event(settings, message_lane=message_lane)
            # Inbound delivery receipts never wait for model or document jobs.
            job_work = False if message_lane else await process_one_job(settings, message_lane=False)
            if not event_work and not job_work:
                await asyncio.sleep(1 if message_lane else 5)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Provider worker encountered a database or configuration error")
            await asyncio.sleep(5)


async def job_worker(provider: str):
    """Separate durable lanes: OCR/model latency cannot block outbound delivery."""
    while True:
        try:
            if not await process_one_job(settings, provider_filter=provider):
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Job lane failed: %s", provider)
            await asyncio.sleep(5)


async def reconciliation_worker():
    next_reconciliation = time.monotonic()
    while True:
        try:
            if settings.asana_work_auto_enabled:
                await enqueue_automatic_asana_work(settings)
            if time.monotonic() >= next_reconciliation and settings.asana_intake_start_at:
                await reconcile_asana_project(settings)
                await reconcile_asana_work(settings)
                next_reconciliation = time.monotonic() + settings.asana_reconciliation_seconds
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Provider reconciliation failed")
        await asyncio.sleep(15)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables and fixtures on application startup
    await init_db()
    await bootstrap_bindings()
    if os.environ.get("FIRM_WORKSPACES_ENABLED") == "true":
        from apps.api.modules.workspace_jobs import workspace_worker
        worker_task = asyncio.create_task(workspace_worker()) if settings.workspace_worker_enabled else None
        try:
            yield
        finally:
            if worker_task is not None:
                worker_task.cancel()
                with suppress(asyncio.CancelledError):
                    await worker_task
        return
    workers = ([asyncio.create_task(provider_worker()), asyncio.create_task(provider_worker(True)),
                asyncio.create_task(reconciliation_worker()),
                *[asyncio.create_task(job_worker(provider)) for provider in ("agent", "meta", "ocr")]]
               if settings.provider_sync_enabled else [])
    from apps.api.modules.push_notifications import worker as push_worker
    if settings.push_enabled:
        workers.append(asyncio.create_task(push_worker(settings)))
    try:
        yield
    finally:
        for worker in workers:
            worker.cancel()
        for worker in workers:
            with suppress(asyncio.CancelledError):
                await worker


app = FastAPI(
    title="Counsel Standard Operational Platform API",
    version="0.1.0",
    description="Modular CRM & Remote MCP backend for the connected firm",
    lifespan=lifespan,
)

# CORS configuration for web UI integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Routes
app.include_router(crm_router)
app.include_router(firm_settings_router)
app.include_router(workspaces_router)
app.include_router(workspace_config_router)
app.include_router(workspace_crm_router)
app.include_router(workspace_crm_details_router)
app.include_router(workspace_data_ops_router)
app.include_router(workspace_team_router)
app.include_router(workspace_website_router)
app.include_router(workspace_whatsapp_router)
app.include_router(workspace_whatsapp_webhook_router)
app.include_router(workspace_integrations_router)
app.include_router(workspace_knowledge_router)
app.include_router(workspace_documents_router)
app.include_router(workspace_alerts_router)
app.include_router(workspace_operations_router)
app.include_router(workspace_ops_billing_router)
app.include_router(workspace_operator_router)
app.include_router(workspace_ai_router)
app.include_router(workspace_followup_router)
app.include_router(mcp_router)
app.include_router(oauth_router)
app.include_router(staff_router)
app.include_router(integrations_router)
app.include_router(agent_control_router)
from apps.api.modules.push_notifications import router as notifications_router
app.include_router(notifications_router)


@app.middleware("http")
async def private_api_responses(request, call_next):
    authorization = request.headers.get("authorization", "")
    if authorization == "NeonDemoSession":
        try:
            subject = await authorize_demo(request)
            request.state.demo_engine = await demo_database(subject)
        except HTTPException as error:
            return JSONResponse({"detail": error.detail}, status_code=error.status_code)
    elif os.environ.get("FIRM_WORKSPACES_ENABLED") == "true":
        path = request.url.path
        if (path.startswith(("/api/", "/mcp")) and
                path != "/api/workspaces" and not path.startswith("/api/workspaces/") and
                path != "/api/webhooks/meta/workspace" and
                not path.startswith("/api/operator/")):
            return JSONResponse({"detail": "This route is unavailable in firm mode."}, status_code=403)
    elif os.environ.get("LEGACY_PILOT_ENABLED", "true" if os.environ.get("ENVIRONMENT") == "test" else "false").lower() != "true":
        path = request.url.path
        if path.startswith((
            "/api/contacts", "/api/enquiries", "/api/conversations", "/api/integrations",
            "/api/staff", "/api/agent-control", "/api/notifications", "/api/firms",
            "/mcp", "/oauth",
        )):
            return JSONResponse({"detail": "Not found."}, status_code=404)
    try:
        response = await call_next(request)
    finally:
        demo_engine = getattr(request.state, "demo_engine", None)
        if demo_engine is not None:
            await demo_engine.dispose()
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
async def health_check():
    """System health check and environment status."""
    connected = False
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        connected = True
    except Exception:
        # Public health checks must not expose connection strings or credentials.
        pass
    body = {
        "status": "healthy" if connected else "degraded",
        "environment": settings.environment.value,
        "version": "0.1.0",
        "service": "counsel-standard-backend",
        "database": {"status": "connected" if connected else "unavailable", "engine": engine.dialect.name},
    }
    return JSONResponse(body, status_code=200 if connected else 503)
