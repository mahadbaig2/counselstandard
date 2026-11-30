"""Assistants can discover, search and page through CRM records using staff OAuth."""
import json
import os

os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test_secret_key_minimum_32_characters_long_for_test"
os.environ["MCP_AUTH_TOKEN"] = "counsel_test_mcp_bearer_token_99999"
import uuid

import pytest

from test_oauth_mcp import configured, rpc


def call(name, **arguments):
    response = rpc("tools/call", {"name": name, "arguments": arguments}).json()
    assert "error" not in response, response
    return json.loads(response["result"]["content"][0]["text"])


def test_search_pagination_filters_and_web_parity():
    marker = "Browse-" + uuid.uuid4().hex
    records = [call("counsel_create_enquiry", contact_name=f"{marker} {i}",
                    contact_email=f"{marker}-{i}@example.test", contact_phone=f"{marker}-{i}",
                    original_request=f"{marker} request", priority="high" if i < 2 else "low")
               for i in range(3)]
    first = call("counsel_list_enquiries", search=marker, limit=2)
    second = call("counsel_list_enquiries", search=marker, limit=2, offset=first["next_offset"])
    assert first["total"] == second["total"] == 3
    assert first["next_offset"] == 2 and second["next_offset"] is None
    ids = [item["id"] for item in first["items"] + second["items"]]
    assert len(set(ids)) == 3 and set(ids) == {item["id"] for item in records}
    filtered = call("counsel_list_enquiries", search=marker, stage="new", priority="high",
                    owner_id=records[0]["owner_id"], service_code=records[0]["service_code"])
    assert filtered["total"] == 2
    assert call("counsel_list_enquiries", contact_id=records[0]["contact_id"])["total"] == 1
    assert call("counsel_list_enquiries", search=records[0]["contact_email"])["total"] == 1
    assert call("counsel_list_enquiries", search=records[0]["contact_phone"])["total"] == 1
    assert call("counsel_list_enquiries", search=marker + "-missing")["items"] == []
    assert call("counsel_list_enquiries", search=marker, offset=100)["next_offset"] is None
    from test_oauth_mcp import client
    web = client.get("/api/enquiries", params={"search": marker, "offset": 2, "limit": 2},
                     headers={"X-User-Id": "usr-test-staff-001"}).json()
    assert web == second["items"]
    assert call("counsel_get_enquiry_audit", enquiry_id=records[0]["display_id"])[0]["actor_id"] == records[0]["owner_id"]


@pytest.mark.parametrize("arguments", [{"limit": 0}, {"limit": 101}, {"offset": -1},
                                       {"stage": "invalid"}, {"priority": "invalid"}])
def test_invalid_browsing_arguments(arguments):
    response = rpc("tools/call", {"name": "counsel_list_enquiries", "arguments": arguments}).json()
    assert response["error"]["code"] == -32602


def test_lookup_tools_support_create_and_assign():
    assert any(s["code"] == "CONSULT-01" for s in call("counsel_list_services"))
    assert any(u["id"] == "usr-test-staff-001" for u in call("counsel_list_users"))
    assert isinstance(call("counsel_search_contacts", offset=0, limit=1), list)


def test_management_catalog_and_uncapped_record_count(monkeypatch):
    import asyncio
    from sqlalchemy import insert
    from apps.api.db.models import Enquiry
    from apps.api.db.session import AsyncSessionLocal
    from apps.api.core import oauth

    marker = uuid.uuid4().hex

    # Use an existing contact from the fixture rather than assuming its UUID.
    contacts = call("counsel_search_contacts", limit=1)
    async def seed():
        async with AsyncSessionLocal() as session:
            await session.execute(insert(Enquiry), [
                {"id": str(uuid.uuid4()), "display_id": f"COUNT-{marker}-{i}",
                 "contact_id": contacts[0]["id"], "original_request": f"Count test {marker}", "is_test": True}
                for i in range(101)
            ])
            await session.commit()
    asyncio.run(seed())
    monkeypatch.setenv("SUPABASE_STAFF_MAPPING", json.dumps({"staff-auth-id": "usr-test-manager-001"}))
    names = {tool["name"] for tool in rpc().json()["result"]["tools"]}
    assert len(names) == 14 and {"counsel_search_contacts", "counsel_list_users",
                                 "counsel_request_asana_work", "counsel_get_asana_work",
                                 "counsel_retry_asana_work"}.issubset(names)
    page = call("counsel_list_enquiries", search=marker, limit=100)
    assert page["total"] == 101 and len(page["items"]) == 100 and page["next_offset"] == 100
    text = rpc("tools/call", {"name": "counsel_get_capabilities", "arguments": {}}).json()["result"]["content"][0]["text"]
    capabilities = json.loads(text.split("\n", 1)[1])
    assert capabilities["enquiry_count"] == call("counsel_list_enquiries")["total"] > 100
    assert set(capabilities["tools"]) == names
