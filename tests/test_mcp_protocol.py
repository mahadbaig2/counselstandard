"""
Automated Gate Test: Minimal MCP Discovery & Authentication (P00-A03)
Exercises MCP JSON-RPC protocol discovery, tool listing, and strictly asserts that
unauthenticated or improperly authenticated requests are denied.
"""

import os
import pytest
from fastapi.testclient import TestClient

# Set environment before importing app
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test_secret_key_minimum_32_characters_long_for_test"
os.environ["MCP_AUTH_TOKEN"] = "counsel_test_mcp_bearer_token_99999"

from apps.api.db.init_db import init_db
from apps.api.main import app

client = TestClient(app)
VALID_TOKEN = "counsel_test_mcp_bearer_token_99999"
AUTH_HEADER = {"Authorization": f"Bearer {VALID_TOKEN}"}


@pytest.fixture(autouse=True)
def ensure_db():
    import asyncio
    asyncio.run(init_db())



def test_unauthenticated_request_denied():
    """Verify unauthenticated requests to /mcp return 401 Unauthorized."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {},
    }
    response = client.post("/mcp", json=payload)
    assert response.status_code == 401
    assert "Missing Authorization header" in response.json().get("detail", "")


def test_invalid_bearer_token_denied():
    """Verify requests with an incorrect token return 401 Unauthorized."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {},
    }
    response = client.post("/mcp", json=payload, headers={"Authorization": "Bearer wrong_token_value"})
    assert response.status_code == 401
    assert "Invalid MCP authentication token" in response.json().get("detail", "")


def test_malformed_auth_header_denied():
    """Verify malformed authorization headers are rejected."""
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    response = client.post("/mcp", json=payload, headers={"Authorization": "Basic dXNlcjpwYXNz"})
    assert response.status_code == 401
    assert "Invalid Authorization format" in response.json().get("detail", "")


def test_authenticated_mcp_initialize():
    """Verify authenticated initialize handshake returns protocol version and server info."""
    payload = {
        "jsonrpc": "2.0",
        "id": "req-init-01",
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "claude-desktop-test", "version": "1.0"},
        },
    }
    response = client.post("/mcp", json=payload, headers=AUTH_HEADER)
    assert response.status_code == 200
    data = response.json()
    assert data["jsonrpc"] == "2.0"
    assert data["id"] == "req-init-01"
    assert data["result"]["protocolVersion"] == "2024-11-05"
    assert data["result"]["serverInfo"]["name"] == "counsel-standard-mcp"
    assert "tools" in data["result"]["capabilities"]


def test_authenticated_mcp_tools_list():
    """Verify authenticated tools/list returns authorized pilot business tools."""
    payload = {
        "jsonrpc": "2.0",
        "id": "req-tools-02",
        "method": "tools/list",
        "params": {},
    }
    response = client.post("/mcp", json=payload, headers=AUTH_HEADER)
    assert response.status_code == 200
    data = response.json()
    tools = data["result"]["tools"]
    tool_names = [t["name"] for t in tools]

    # Required baseline tools for pilot scope
    expected_tools = [
        "counsel_get_capabilities",
        "counsel_get_enquiry",
        "counsel_create_enquiry",
        "counsel_assign_owner",
        "counsel_set_next_action",
        "counsel_update_enquiry_stage",
    ]
    for expected in expected_tools:
        assert expected in tool_names, f"Expected tool '{expected}' missing from MCP discovery catalog"
    for name in ("counsel_list_enquiries", "counsel_get_enquiry_audit", "counsel_list_services", "counsel_list_users", "counsel_search_contacts"):
        assert name in tool_names

    # Verify all tools have valid JSON Schema descriptions
    for tool in tools:
        assert "description" in tool
        assert "inputSchema" in tool
        assert tool["inputSchema"].get("type") == "object"


def test_authenticated_mcp_tool_execution():
    """Verify authenticated tools/call executes properly."""
    payload = {
        "jsonrpc": "2.0",
        "id": "req-exec-03",
        "method": "tools/call",
        "params": {
            "name": "counsel_get_capabilities",
            "arguments": {},
        },
    }
    response = client.post("/mcp", json=payload, headers=AUTH_HEADER)
    assert response.status_code == 200
    data = response.json()
    assert "result" in data
    assert "content" in data["result"]
    assert len(data["result"]["content"]) > 0
    assert "operational" in data["result"]["content"][0]["text"].lower()


def test_unknown_tool_returns_error():
    """Verify calling an undefined tool returns a JSON-RPC error."""
    payload = {
        "jsonrpc": "2.0",
        "id": "req-unknown-04",
        "method": "tools/call",
        "params": {
            "name": "non_existent_tool",
            "arguments": {},
        },
    }
    response = client.post("/mcp", json=payload, headers=AUTH_HEADER)
    assert response.status_code == 200
    data = response.json()
    assert data["error"]["code"] == -32601
    assert "not found" in data["error"]["message"]
