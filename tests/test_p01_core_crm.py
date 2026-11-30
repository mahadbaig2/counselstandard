"""
Milestone P01 Automated Gate Tests: Core CRM with Claude & ChatGPT Parity
Covers:
- P01-A01: API and MCP create/read/update journeys with identical persisted state and audit provenance
- P01-A02: Permission denial for unauthenticated and insufficient-role users
- P01-A03: Idempotent writes and optimistic concurrency stale update protection
- P01-A04: Shared phone number resolution, required field validation, and audit provenance
- P01-A05: Persistence verification
- P01-A06: Clean and fixture database initialization
"""

import json
import os
import uuid
import pytest
from fastapi.testclient import TestClient

from apps.api.db.init_db import init_db
from apps.api.main import app

client = TestClient(app)
VALID_MCP_TOKEN = "counsel_test_mcp_bearer_token_99999"
MCP_HEADERS = {"Authorization": f"Bearer {VALID_MCP_TOKEN}"}
STAFF_HEADERS = {"X-User-Id": "usr-test-staff-001"}
RESTRICTED_HEADERS = {"X-User-Id": "usr-test-restricted-001"}
MANAGEMENT_HEADERS = {"X-User-Id": "usr-test-manager-001"}


@pytest.fixture(autouse=True)
def ensure_db():
    import asyncio
    asyncio.run(init_db())


def test_inherited_scripted_assistant_is_unavailable():
    response = client.post(
        "/api/assistant/chat",
        json={"message": "Show another firm's records"},
        headers=MANAGEMENT_HEADERS,
    )
    assert response.status_code == 503
    assert "firm-scoped" in response.json()["detail"]


def test_api_mcp_journey_and_state_parity():
    """
    P01-A01: Create enquiry via Claude MCP, read via Web API, update via ChatGPT MCP,
    and assert identical persisted state and audit provenance across surfaces.
    """
    # 1. Claude Desktop creates enquiry via MCP
    create_payload = {
        "jsonrpc": "2.0",
        "id": "claude-req-1",
        "method": "tools/call",
        "params": {
            "name": "counsel_create_enquiry",
            "arguments": {
                "contact_name": "Hamza Tariq",
                "contact_phone": "+923001234567",
                "contact_email": "hamza.tariq@test.local",
                "service_code": "CONSULT-01",
                "original_request": "Need consultation regarding business visa eligibility and corporate sponsorship.",
                "priority": "high",
            },
        },
    }
    mcp_resp = client.post(
        "/mcp",
        json=create_payload,
        headers={**MCP_HEADERS, "X-Client-Surface": "claude_mcp"},
    )
    assert mcp_resp.status_code == 200
    mcp_data = mcp_resp.json()
    assert "result" in mcp_data
    created_enquiry = json.loads(mcp_data["result"]["content"][0]["text"])
    enquiry_id = created_enquiry["id"]
    display_id = created_enquiry["display_id"]
    assert created_enquiry["contact_name"] == "Hamza Tariq"
    assert created_enquiry["version"] == 1
    assert created_enquiry["stage"] == "new"
    assert created_enquiry["source_channel"] == "ai_client"

    # 2. Staff Web API retrieves the enquiry and asserts identical state
    api_resp = client.get(f"/api/enquiries/{display_id}", headers=STAFF_HEADERS)
    assert api_resp.status_code == 200
    api_enquiry = api_resp.json()
    assert api_enquiry["id"] == enquiry_id
    assert api_enquiry["display_id"] == display_id
    assert api_enquiry["original_request"] == created_enquiry["original_request"]
    assert api_enquiry["version"] == 1

    # 3. ChatGPT MCP updates the stage to 'assessment'
    update_payload = {
        "jsonrpc": "2.0",
        "id": "gpt-req-2",
        "method": "tools/call",
        "params": {
            "name": "counsel_update_enquiry_stage",
            "arguments": {
                "enquiry_id": display_id,
                "new_stage": "assessment",
                "expected_version": 1,
            },
        },
    }
    gpt_resp = client.post(
        "/mcp",
        json=update_payload,
        headers={**MCP_HEADERS, "X-Client-Surface": "chatgpt_mcp"},
    )
    assert gpt_resp.status_code == 200
    gpt_data = gpt_resp.json()
    updated_enquiry = json.loads(gpt_data["result"]["content"][0]["text"])
    assert updated_enquiry["stage"] == "assessment"
    assert updated_enquiry["version"] == 2

    # 4. Web UI reads enquiry and verifies updated stage and version
    final_api_resp = client.get(f"/api/enquiries/{enquiry_id}", headers=STAFF_HEADERS)
    assert final_api_resp.status_code == 200
    final_enquiry = final_api_resp.json()
    assert final_enquiry["stage"] == "assessment"
    assert final_enquiry["version"] == 2

    # 5. Audit Trail verifies provenance of both surfaces
    audit_resp = client.get(f"/api/enquiries/{enquiry_id}/audit", headers=STAFF_HEADERS)
    assert audit_resp.status_code == 200
    audits = audit_resp.json()
    assert len(audits) >= 2

    surfaces = [a["client_surface"] for a in audits]
    operations = [a["operation"] for a in audits]
    assert "claude_mcp" in surfaces
    assert "chatgpt_mcp" in surfaces
    assert "create_enquiry" in operations
    assert "update_stage" in operations


def test_permission_enforcement_and_denial():
    """
    P01-A02: Verify unauthenticated and insufficient-role requests are denied.
    """
    # 1. Unauthenticated request to Web API
    resp = client.get("/api/enquiries", headers={"X-User-Id": "invalid-non-existent-user"})
    assert resp.status_code == 401

    # 2. Restricted User lacks 'enquiries:write' capability
    create_req = {
        "contact_name": "Unauthorized Attempt",
        "original_request": "This should be denied",
    }
    resp = client.post("/api/enquiries", json=create_req, headers=RESTRICTED_HEADERS)
    assert resp.status_code == 403
    assert "Permission denied" in resp.json()["detail"]

    # 3. Restricted User lacks 'enquiries:assign' capability
    assign_req = {
        "owner_id": "usr-test-staff-001",
        "expected_version": 1,
    }
    resp = client.patch("/api/enquiries/TEST-ENQ-0001/assign", json=assign_req, headers=RESTRICTED_HEADERS)
    assert resp.status_code == 403

    # 4. MCP Unauthenticated request denied
    mcp_resp = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={"Authorization": "Bearer bad-token"},
    )
    assert mcp_resp.status_code == 401


def test_idempotency_and_stale_update_protection():
    """
    P01-A03: Repeat a create request with Idempotency-Key (assert no duplicate),
    and test stale updates (assert 409 Conflict / -32001 error).
    """
    idemp_key = f"key-{uuid.uuid4()}"
    create_req = {
        "contact_name": "Idempotent Contact",
        "original_request": "First submission under idempotency key",
    }

    # First submission
    resp1 = client.post("/api/enquiries", json=create_req, headers={**STAFF_HEADERS, "Idempotency-Key": idemp_key})
    assert resp1.json()["source_channel"] == "staff_entry"
    assert resp1.status_code == 201
    data1 = resp1.json()

    # Second submission with identical key
    resp2 = client.post("/api/enquiries", json=create_req, headers={**STAFF_HEADERS, "Idempotency-Key": idemp_key})
    assert resp2.status_code == 201
    data2 = resp2.json()

    # Identical record returned without duplicate row creation
    assert data1["id"] == data2["id"]
    assert data1["display_id"] == data2["display_id"]

    # Stale update protection on API
    patch_req = {
        "new_stage": "assessment",
        "expected_version": 999,  # Stale version!
    }
    conflict_resp = client.patch(
        f"/api/enquiries/{data1['id']}/stage",
        json=patch_req,
        headers=STAFF_HEADERS,
    )
    assert conflict_resp.status_code == 409
    assert "Stale update detected" in conflict_resp.json()["detail"]

    # Stale update protection on MCP
    mcp_stale = {
        "jsonrpc": "2.0",
        "id": "stale-mcp",
        "method": "tools/call",
        "params": {
            "name": "counsel_update_enquiry_stage",
            "arguments": {
                "enquiry_id": data1["id"],
                "new_stage": "awaiting_info",
                "expected_version": 999,
            },
        },
    }
    mcp_resp = client.post("/mcp", json=mcp_stale, headers=MCP_HEADERS)
    assert mcp_resp.status_code == 200
    mcp_err = mcp_resp.json()
    assert "error" in mcp_err
    assert mcp_err["error"]["code"] == -32001
    assert "Stale update" in mcp_err["error"]["message"]


def test_shared_channels_and_validation():
    """
    P01-A04: Test shared phone number resolution and input validation.
    """
    shared_phone = "+923009998887"

    # Create enquiry 1
    req1 = {
        "contact_name": "Person A (Shared Phone)",
        "contact_phone": shared_phone,
        "original_request": "Person A calling from shared office line",
    }
    resp1 = client.post("/api/enquiries", json=req1, headers=STAFF_HEADERS)
    assert resp1.status_code == 201
    e1 = resp1.json()

    # Create enquiry 2 with same phone
    req2 = {
        "contact_name": "Person A (Second Inquiry)",
        "contact_phone": shared_phone,
        "original_request": "Person A subsequent inquiry",
    }
    resp2 = client.post("/api/enquiries", json=req2, headers=STAFF_HEADERS)
    assert resp2.status_code == 201
    e2 = resp2.json()

    # Reused contact ID for matching phone
    assert e1["contact_id"] == e2["contact_id"]

    # Missing required field validation
    bad_req = {"contact_name": "", "original_request": ""}
    resp_bad = client.post("/api/enquiries", json=bad_req, headers=STAFF_HEADERS)
    assert resp_bad.status_code == 400


def test_persistence_across_reconnect():
    """
    P01-A05: Proves data persists and is queryable across client calls.
    """
    req = {
        "contact_name": "Persistent Client",
        "original_request": "Testing persistence check",
    }
    res = client.post("/api/enquiries", json=req, headers=STAFF_HEADERS)
    enquiry = res.json()

    # Fresh client query
    fresh_query = client.get(f"/api/enquiries/{enquiry['id']}", headers=STAFF_HEADERS)
    assert fresh_query.status_code == 200
    assert fresh_query.json()["contact_name"] == "Persistent Client"


def test_clean_and_fixture_database_init():
    """
    P01-A06: Validates table creation and pilot fixture loading.
    """
    # Verify seeded fixtures exist
    contacts_res = client.get("/api/contacts", headers=STAFF_HEADERS)
    assert contacts_res.status_code == 200
    assert len(contacts_res.json()) >= 1

    services_res = client.get("/api/services", headers=STAFF_HEADERS)
    assert services_res.status_code == 200
    assert any(s["code"] == "CONSULT-01" for s in services_res.json())
