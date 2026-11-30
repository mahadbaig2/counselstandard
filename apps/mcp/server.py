"""
Counsel Standard Remote MCP Gateway Service
Implements Model Context Protocol (MCP) JSON-RPC 2.0 interface for Claude Desktop and ChatGPT.
Wires tool execution directly to central CRM business services with live database persistence
and append-only audit event logging.
"""

import json
import uuid
import os
import secrets
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from jsonschema import validate, ValidationError as SchemaError
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import load_settings
from apps.api.core.oauth import StaffIdentity, challenge, resolve_staff, resource_url
from apps.api.db.models import User, Role
from apps.api.db.session import AsyncSessionLocal, get_db
from apps.api.modules import crm_service
from apps.api.modules.staff_service import web_origin
from apps.api.modules.crm_service import (
    RecordNotFoundError,
    StaleUpdateError,
    ValidationError as ServiceValidationError,
)

router = APIRouter(prefix="/mcp", tags=["mcp"])

MCP_PROTOCOL_VERSION = "2025-11-25"

AVAILABLE_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "counsel_get_capabilities",
        "description": "Returns current Counsel Standard module capabilities, supported filters, and database connection status.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "counsel_search_contacts",
        "description": "Search contacts by name, email, phone number, or display reference. An empty query lists contacts; use offset to retrieve subsequent pages.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "offset": {"type": "integer", "minimum": 0, "default": 0},
                "query": {"type": "string", "description": "Search term for contact name, phone, or email"},
                "limit": {"type": "integer", "default": 10, "description": "Maximum records to return", "minimum": 1, "maximum": 100},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "counsel_get_enquiry",
        "description": "Retrieve detailed information for a specific enquiry by UUID or display reference (e.g. TEST-ENQ-0001).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "enquiry_id": {"type": "string", "description": "UUID or display reference (e.g. TEST-ENQ-0001)"},
            },
            "required": ["enquiry_id"],
        },
    },
    {
        "name": "counsel_create_enquiry",
        "description": "Create a new client enquiry with contact details, service selection, and intake statement.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "contact_name": {"type": "string", "description": "Full name of the contact"},
                "contact_phone": {"type": "string", "description": "Primary phone number"},
                "contact_email": {"type": "string", "description": "Primary email address"},
                "service_code": {"type": "string", "default": "CONSULT-01", "description": "Approved service code"},
                "original_request": {"type": "string", "description": "Raw intake statement or enquiry text"},
                "priority": {"type": "string", "default": "medium", "enum": ["low", "medium", "high", "urgent"]},
                "next_action": {"type": "string", "default": "Initial qualification and follow-up"},
            },
            "required": ["contact_name", "original_request"],
        },
    },
    {
        "name": "counsel_assign_owner",
        "description": "Assign or reassign an owner to an existing enquiry.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "enquiry_id": {"type": "string", "description": "UUID or display reference"},
                "owner_id": {"type": "string", "description": "User ID of the assigned staff member"},
                "expected_version": {"type": "integer", "description": "Current version of the enquiry for concurrency locking"},
            },
            "required": ["enquiry_id", "owner_id", "expected_version"],
        },
    },
    {
        "name": "counsel_set_next_action",
        "description": "Set the accountable next action description on an enquiry.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "enquiry_id": {"type": "string", "description": "UUID or display reference"},
                "next_action": {"type": "string", "description": "Specific, actionable next step"},
                "expected_version": {"type": "integer", "description": "Current version of the enquiry for concurrency locking"},
            },
            "required": ["enquiry_id", "next_action", "expected_version"],
        },
    },
    {
        "name": "counsel_update_enquiry_stage",
        "description": "Update the operational stage of an enquiry following approved transition rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "enquiry_id": {"type": "string", "description": "UUID or display reference"},
                "new_stage": {
                    "type": "string",
                    "enum": ["new", "identity_review", "awaiting_info", "assessment", "meeting_requested"],
                    "description": "Target lifecycle stage",
                },
                "expected_version": {"type": "integer", "description": "Current version of the enquiry for concurrency locking"},
            },
            "required": ["enquiry_id", "new_stage", "expected_version"],
        },
    },
]


AVAILABLE_TOOLS.extend(
[{'name': 'counsel_list_enquiries',
  'description': 'List or search all enquiries. No arguments lists recent records. Combine '
                 'filters; follow next_offset until null to retrieve all matches. Returns total '
                 'count and full records with version for updates.',
  'inputSchema': {'type': 'object',
                  'properties': {'search': {'type': 'string',
                                            'description': 'Search reference, request, summary, '
                                                           'next action, contact name/email/phone, '
                                                           'or service.'},
                                 'stage': {'type': 'string',
                                           'enum': ['new',
                                                    'identity_review',
                                                    'awaiting_info',
                                                    'assessment',
                                                    'meeting_requested']},
                                 'owner_id': {'type': 'string'},
                                 'priority': {'type': 'string',
                                              'enum': ['low', 'medium', 'high', 'urgent']},
                                 'service_code': {'type': 'string'},
                                 'contact_id': {'type': 'string'},
                                 'limit': {'type': 'integer',
                                           'minimum': 1,
                                           'maximum': 100,
                                           'default': 50},
                                 'offset': {'type': 'integer', 'minimum': 0, 'default': 0}},
                  'additionalProperties': False}},
 {'name': 'counsel_get_enquiry_audit',
  'description': 'Read the chronological audit history for an enquiry by UUID or display '
                 'reference.',
  'inputSchema': {'type': 'object',
                  'properties': {'enquiry_id': {'type': 'string'}},
                  'required': ['enquiry_id'],
                  'additionalProperties': False}},
 {'name': 'counsel_list_services',
  'description': 'List active approved services and their codes, fees, and currency. Use '
                 'service_code when creating enquiries.',
  'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
 {'name': 'counsel_list_users',
  'description': 'List active staff IDs, names, emails and roles. Use an owner ID from here when '
                 'assigning an enquiry.',
  'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}}]
)

AVAILABLE_TOOLS.extend([
    {"name": "counsel_request_asana_work",
     "description": "Queue the recorded next action as one assigned task in the approved synthetic Asana test project. The enquiry must have an approved owner and due date.",
     "inputSchema": {"type": "object", "properties": {"enquiry_id": {"type": "string"},
         "expected_version": {"type": "integer"}},
                     "required": ["enquiry_id", "expected_version"], "additionalProperties": False}},
    {"name": "counsel_get_asana_work",
     "description": "Read delivery and completion status of the synthetic enquiry work task.",
     "inputSchema": {"type": "object", "properties": {"enquiry_id": {"type": "string"}},
                     "required": ["enquiry_id"], "additionalProperties": False}},
    {"name": "counsel_retry_asana_work",
     "description": "Retry a failed synthetic Asana work request after its cause has been resolved. Recovery searches the test project before creation.",
     "inputSchema": {"type": "object", "properties": {"enquiry_id": {"type": "string"}},
                     "required": ["enquiry_id"], "additionalProperties": False}},
])


class JsonRpcRequest(BaseModel):
    jsonrpc: str
    id: Optional[Any] = None
    method: str
    params: Optional[Dict[str, Any]] = None


TOOL_PERMISSIONS = {
    "counsel_get_capabilities": "enquiries:read",
    "counsel_search_contacts": "contacts:read",
    "counsel_get_enquiry": "enquiries:read",
    "counsel_list_enquiries": "enquiries:read",
    "counsel_get_enquiry_audit": "enquiries:read",
    "counsel_list_services": "enquiries:read",
    "counsel_list_users": "enquiries:assign",
    "counsel_create_enquiry": "enquiries:write",
    "counsel_assign_owner": "enquiries:assign",
    "counsel_set_next_action": "enquiries:write",
    "counsel_update_enquiry_stage": "enquiries:write",
    "counsel_request_asana_work": "enquiries:write",
    "counsel_get_asana_work": "enquiries:read",
    "counsel_retry_asana_work": "enquiries:write",
}


def permitted_tools(staff):
    return [{**tool, "securitySchemes": [{"type": "oauth2", "scopes": ["openid"]}],
             "annotations": {"readOnlyHint": TOOL_PERMISSIONS[tool["name"]].endswith(":read"),
                             "destructiveHint": False, "openWorldHint": False}}
            for tool in AVAILABLE_TOOLS if TOOL_PERMISSIONS[tool["name"]] in staff.permissions]


class JsonRpcResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: Optional[Any] = None
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


async def verify_mcp_auth(authorization: Optional[str] = Header(None)) -> StaffIdentity:
    """Enforces Bearer token authentication on all MCP endpoints."""
    if not authorization:
        raise challenge("Missing Authorization header. Bearer token required.")

    parts = authorization.split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise challenge("Invalid Authorization format. Expected 'Bearer <token>'.")

    token = parts[1]
    try:
        settings = load_settings()
        expected_token = settings.mcp_auth_token
    except Exception:
        expected_token = os.environ.get("MCP_AUTH_TOKEN", "")

    # Shared fixture tokens exist solely for the isolated automated test suite.
    if os.environ.get("ENVIRONMENT") == "test" and expected_token and secrets.compare_digest(token, expected_token):
        async with AsyncSessionLocal() as session:
            user = await session.get(User, "usr-test-manager-001")
            role = await session.get(Role, user.role_id) if user else None
            if not user or not user.is_active:
                raise challenge()
            return StaffIdentity(user.id, user.name, role.permissions if role else [], "test_mcp")
    if "." not in token:
        raise challenge("Invalid MCP authentication token. Staff OAuth sign-in is required.")
    return await resolve_staff(token)


@router.get("/capabilities")
async def get_capabilities(_token: StaffIdentity = Depends(verify_mcp_auth)):
    """Returns server capabilities and connection status for authenticated clients."""
    return {
        "server": "counsel-standard-mcp",
        "version": "0.1.0",
        "protocol_version": MCP_PROTOCOL_VERSION,
        "authenticated": True,
        "supported_tools_count": len(permitted_tools(_token)),
    }


@router.get("")
@router.delete("")
async def unsupported_stream(_staff: StaffIdentity = Depends(verify_mcp_auth)):
    # Stateless JSON response mode does not open an SSE stream or create sessions.
    return Response(status_code=405, headers={"Allow": "POST"})


@router.post("", response_model=JsonRpcResponse, response_model_exclude_none=True)
async def handle_jsonrpc(
    request: JsonRpcRequest,
    http_request: Request,
    x_client_surface: Optional[str] = Header(None, alias="X-Client-Surface"),
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-Id"),
    _token: StaffIdentity = Depends(verify_mcp_auth),
):
    """JSON-RPC 2.0 endpoint handling MCP protocol handshake and tool execution with live CRM persistence."""
    method = request.method
    origin = http_request.headers.get("origin")
    if origin:
        allowed_origins = set()
        if os.environ.get("MCP_PUBLIC_URL"):
            allowed_origins.add(resource_url().rsplit("/", 1)[0])
        if os.environ.get("APP_PUBLIC_URL"):
            allowed_origins.add(web_origin())
        if origin not in allowed_origins:
            raise HTTPException(403, "Untrusted request origin.")
    protocol = http_request.headers.get("mcp-protocol-version")
    supported = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
    if protocol and protocol not in supported:
        raise HTTPException(400, "Unsupported MCP protocol version.")
    accept = http_request.headers.get("accept", "*/*")
    if not any(media in accept for media in ("application/json", "text/event-stream", "*/*")):
        raise HTTPException(406, "Accept application/json and text/event-stream for MCP requests.")
    client_surface = (x_client_surface or "claude_mcp") if _token.surface == "test_mcp" else _token.surface
    correlation_id = x_correlation_id or str(uuid.uuid4())

    if request.jsonrpc != "2.0":
        return JsonRpcResponse(id=request.id, error={"code": -32600, "message": "Invalid JSON-RPC version."})
    if request.id is None:
        if method.startswith("notifications/"):
            return Response(status_code=202)
        return JSONResponse(status_code=400, content={"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Request ID required."}})
    if method == "ping":
        return JsonRpcResponse(id=request.id, result={})

    # 1. MCP Handshake: initialize
    if method == "initialize":
        return JsonRpcResponse(
            id=request.id,
            result={
                "protocolVersion": (request.params or {}).get("protocolVersion") if (request.params or {}).get("protocolVersion") in supported else "2025-11-25",
                "capabilities": {
                    "tools": {"listChanged": False},
                },
                "serverInfo": {
                    "name": "counsel-standard-mcp",
                    "version": "0.1.0",
                },
            },
        )

    # 2. Tool Discovery: tools/list
    elif method == "tools/list":
        return JsonRpcResponse(
            id=request.id,
            result={
                "tools": permitted_tools(_token),
            },
        )

    # 3. Tool Execution: tools/call
    elif method == "tools/call":
        params = request.params or {}
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        if not tool_name:
            return JsonRpcResponse(
                id=request.id,
                error={"code": -32602, "message": "Missing 'name' in tools/call parameters."},
            )

        matching_tool = next((t for t in AVAILABLE_TOOLS if t["name"] == tool_name), None)
        if not matching_tool:
            return JsonRpcResponse(
                id=request.id,
                error={"code": -32601, "message": f"Tool '{tool_name}' not found."},
            )

        if TOOL_PERMISSIONS[tool_name] not in _token.permissions:
            return JsonRpcResponse(id=request.id, result={"isError": True, "content": [{"type": "text", "text": "Your staff role does not permit this operation."}]})
        try:
            validate(arguments, matching_tool["inputSchema"])
        except SchemaError:
            return JsonRpcResponse(id=request.id, error={"code": -32602, "message": "Invalid tool arguments."})

        # Execute business tool against live database
        async with AsyncSessionLocal() as session:
            try:
                if tool_name == "counsel_get_capabilities":
                    capabilities = {
                        "enquiry_count": await crm_service.count_enquiries(session),
                        "tools": [tool["name"] for tool in permitted_tools(_token)],
                        "permissions": _token.permissions,
                        "enquiry_filters": ["search", "stage", "owner_id", "priority", "service_code", "contact_id"],
                        "pagination": {"limit_max": 100, "method": "offset", "next_offset": "Follow until null to list all enquiries"},
                        "modules": ["contacts", "enquiries", "services", "staff", "audit"],
                    }
                    return JsonRpcResponse(id=request.id, result={"content": [{"type": "text", "text":
                        "Counsel Standard Operational CRM MCP Gateway\n" + json.dumps(capabilities, indent=2)}]})

                elif tool_name == "counsel_list_enquiries":
                    filters = {key: arguments[key] for key in ("stage", "owner_id", "search", "priority", "service_code", "contact_id") if key in arguments}
                    limit, offset = arguments.get("limit", 50), arguments.get("offset", 0)
                    records = await crm_service.list_enquiries(session, **filters, limit=limit, offset=offset)
                    total = await crm_service.count_enquiries(session, **filters)
                    page = {"items": records, "total": total, "limit": limit, "offset": offset,
                            "next_offset": offset + len(records) if offset + len(records) < total else None}
                    return JsonRpcResponse(id=request.id, result={"content": [{"type": "text", "text": json.dumps(page, indent=2)}]})

                elif tool_name in {"counsel_get_enquiry_audit", "counsel_list_services", "counsel_list_users"}:
                    if tool_name == "counsel_get_enquiry_audit":
                        await crm_service.get_enquiry(session, arguments["enquiry_id"])
                        records = await crm_service.get_audit_trail(session, arguments["enquiry_id"])
                    elif tool_name == "counsel_list_services":
                        records = await crm_service.list_services(session)
                    else:
                        records = await crm_service.list_users(session)
                    return JsonRpcResponse(id=request.id, result={"content": [{"type": "text", "text": json.dumps(records, indent=2)}]})

                elif tool_name == "counsel_search_contacts":
                    query = arguments.get("query", "")
                    limit = int(arguments.get("limit", 10))
                    contacts = await crm_service.search_contacts(session, query=query, limit=limit, offset=arguments.get("offset", 0))
                    return JsonRpcResponse(
                        id=request.id,
                        result={"content": [{"type": "text", "text": json.dumps(contacts, indent=2)}]},
                    )

                elif tool_name == "counsel_get_enquiry":
                    enquiry_id = arguments.get("enquiry_id")
                    if not enquiry_id:
                        return JsonRpcResponse(id=request.id, error={"code": -32602, "message": "Missing 'enquiry_id'"})
                    enquiry = await crm_service.get_enquiry(session, enquiry_id)
                    return JsonRpcResponse(
                        id=request.id,
                        result={"content": [{"type": "text", "text": json.dumps(enquiry, indent=2)}]},
                    )

                elif tool_name in {"counsel_request_asana_work", "counsel_get_asana_work", "counsel_retry_asana_work"}:
                    from apps.api.modules.intake_service import (NeedsReview, get_asana_work_status,
                        request_asana_work, retry_asana_work)
                    if tool_name in {"counsel_request_asana_work", "counsel_retry_asana_work"}:
                        try:
                            if tool_name == "counsel_request_asana_work":
                                result = await request_asana_work(session, arguments["enquiry_id"],
                                    load_settings(), _token.id, _token.name, client_surface, correlation_id,
                                    arguments["expected_version"])
                            else:
                                result = await retry_asana_work(session, arguments["enquiry_id"],
                                    _token.id, _token.name, client_surface, correlation_id)
                        except NeedsReview as exc:
                            return JsonRpcResponse(id=request.id, result={"isError": True,
                                "content": [{"type": "text", "text": str(exc)}]})
                    else:
                        result = await get_asana_work_status(session, arguments["enquiry_id"])
                    return JsonRpcResponse(id=request.id, result={"content": [
                        {"type": "text", "text": json.dumps(result, indent=2)}]})

                elif tool_name == "counsel_create_enquiry":
                    created = await crm_service.create_enquiry(
                        session=session,
                        contact_name=arguments.get("contact_name"),
                        original_request=arguments.get("original_request"),
                        contact_phone=arguments.get("contact_phone"),
                        contact_email=arguments.get("contact_email"),
                        service_code=arguments.get("service_code", "CONSULT-01"),
                        priority=arguments.get("priority", "medium"),
                        next_action=arguments.get("next_action", "Initial qualification and follow-up"),
                        actor_id=_token.id,
                        actor_name=_token.name,
                        client_surface=client_surface,
                        source_channel="ai_client",
                        correlation_id=correlation_id,
                    )
                    return JsonRpcResponse(
                        id=request.id,
                        result={"content": [{"type": "text", "text": json.dumps(created, indent=2)}]},
                    )

                elif tool_name == "counsel_assign_owner":
                    enquiry_id = arguments.get("enquiry_id")
                    owner_id = arguments.get("owner_id")
                    expected_version = int(arguments.get("expected_version", 1))
                    updated = await crm_service.assign_enquiry_owner(
                        session=session,
                        enquiry_id=enquiry_id,
                        owner_id=owner_id,
                        expected_version=expected_version,
                        actor_id=_token.id,
                        actor_name=_token.name,
                        client_surface=client_surface,
                        correlation_id=correlation_id,
                    )
                    return JsonRpcResponse(
                        id=request.id,
                        result={"content": [{"type": "text", "text": json.dumps(updated, indent=2)}]},
                    )

                elif tool_name == "counsel_set_next_action":
                    enquiry_id = arguments.get("enquiry_id")
                    next_action = arguments.get("next_action")
                    expected_version = int(arguments.get("expected_version", 1))
                    updated = await crm_service.set_enquiry_next_action(
                        session=session,
                        enquiry_id=enquiry_id,
                        next_action=next_action,
                        expected_version=expected_version,
                        actor_id=_token.id,
                        actor_name=_token.name,
                        client_surface=client_surface,
                        correlation_id=correlation_id,
                    )
                    return JsonRpcResponse(
                        id=request.id,
                        result={"content": [{"type": "text", "text": json.dumps(updated, indent=2)}]},
                    )

                elif tool_name == "counsel_update_enquiry_stage":
                    enquiry_id = arguments.get("enquiry_id")
                    new_stage = arguments.get("new_stage")
                    expected_version = int(arguments.get("expected_version", 1))
                    updated = await crm_service.update_enquiry_stage(
                        session=session,
                        enquiry_id=enquiry_id,
                        new_stage=new_stage,
                        expected_version=expected_version,
                        actor_id=_token.id,
                        actor_name=_token.name,
                        client_surface=client_surface,
                        correlation_id=correlation_id,
                    )
                    return JsonRpcResponse(
                        id=request.id,
                        result={"content": [{"type": "text", "text": json.dumps(updated, indent=2)}]},
                    )

            except StaleUpdateError as e:
                return JsonRpcResponse(id=request.id, error={"code": -32001, "message": str(e)})
            except RecordNotFoundError as e:
                return JsonRpcResponse(id=request.id, error={"code": -32004, "message": str(e)})
            except ServiceValidationError as e:
                return JsonRpcResponse(id=request.id, error={"code": -32602, "message": str(e)})
            except Exception as e:
                return JsonRpcResponse(id=request.id, error={"code": -32603, "message": "The operation failed. Contact the maintainer with the correlation ID."})

    # 4. Unknown Method
    else:
        return JsonRpcResponse(
            id=request.id,
            error={"code": -32601, "message": f"Method '{method}' not implemented."},
        )
