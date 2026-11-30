"""M10: Cross-tenant, revoked-member, and suspended-firm isolation matrix."""

import re
import uuid

from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app

TEST_FIRM = {
    "jurisdiction": "GB",
    "currency": "GBP",
    "locale": "en-GB",
    "timezone": "Europe/London",
    "preview_acknowledgement": "fictional-preview-v1",
}

_PARAM_RE = re.compile(r"\{([^}]+)\}")


def _mock_neon(monkeypatch, suffix: str):
    monkeypatch.setenv("FIRM_WORKSPACES_ENABLED", "true")
    monkeypatch.setenv("NEON_WORKSPACE_AUTH_URL", f"https://auth.fake.neon.tech/{suffix}/auth")

    async def neon_session(url, cookie):
        name = cookie.split("=", 1)[1]
        return {"user": {"id": name, "name": name, "email": f"{name}@example.test", "emailVerified": True}}

    monkeypatch.setattr(workspace_identity, "neon_session", neon_session)


def _auth(name: str) -> dict[str, str]:
    return {"Authorization": "NeonWorkspaceSession", "Cookie": "__Secure-neon-auth.session_token=" + name}


def _workspace_routes() -> list[tuple[str, str]]:
    routes: list[tuple[str, str]] = []
    paths = app.openapi().get("paths", {})
    for path, operations in paths.items():
        if not path.startswith("/api/workspaces/{organization_id}"):
            continue
        for method in sorted(operations):
            upper = method.upper()
            if upper in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
                routes.append((upper, path))
    return routes


def _materialize_path(path: str, organization_id: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name == "organization_id":
            return organization_id
        if name == "provider":
            return "asana"
        return str(uuid.uuid4())

    return _PARAM_RE.sub(_replace, path)


def test_workspace_isolation_matrix(monkeypatch):
    _mock_neon(monkeypatch, "m10-matrix")
    owner_a, owner_b, revoked_a, owner_c = map(
        _auth, ("m10-owner-a", "m10-owner-b", "m10-revoked-a", "m10-owner-c"),
    )
    routes = _workspace_routes()
    assert len(routes) >= 40

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json={**TEST_FIRM, "name": "Matrix Firm A"})
        assert firm_a.status_code == 200, firm_a.text
        org_a = firm_a.json()["organization_id"]

        firm_b = client.post("/api/workspaces", headers=owner_b, json={**TEST_FIRM, "name": "Matrix Firm B"})
        assert firm_b.status_code == 200, firm_b.text

        firm_c = client.post("/api/workspaces", headers=owner_c, json={**TEST_FIRM, "name": "Matrix Firm C"})
        assert firm_c.status_code == 200, firm_c.text
        org_c = firm_c.json()["organization_id"]

        # Invite, accept, then remove revoked_a from Firm A.
        inv = client.post(
            f"/api/workspaces/{org_a}/invitations",
            headers=owner_a,
            json={"email": "m10-revoked-a@example.test", "role": "staff"},
        )
        assert inv.status_code == 201, inv.text
        acc = client.post(
            "/api/workspaces/invitations/accept",
            headers=revoked_a,
            json={"token": inv.json()["token"]},
        )
        assert acc.status_code == 200, acc.text
        team = client.get(f"/api/workspaces/{org_a}/team", headers=owner_a).json()
        revoked_member = next(m for m in team["members"] if m["name"] == "m10-revoked-a")
        user_id = revoked_member.get("user_id") or revoked_member["id"]
        rem = client.patch(
            f"/api/workspaces/{org_a}/team/{user_id}/revoke",
            headers=owner_a,
        )
        assert rem.status_code == 200, rem.text

        # Suspend Firm C.
        susp = client.patch(
            f"/api/workspaces/{org_c}/suspension",
            headers=owner_c,
            json={"suspended": True, "reason": "m10 isolation test"},
        )
        assert susp.status_code == 200, susp.text

        for method, template in routes:
            url_a = _materialize_path(template, org_a)
            kwargs = {"json": {}} if method in {"POST", "PATCH", "PUT"} else {}

            # Cross-tenant Firm B -> Firm A must never succeed or 500.
            resp_b = client.request(method, url_a, headers=owner_b, **kwargs)
            assert resp_b.status_code in {403, 404, 422}, (
                f"Cross-tenant {method} {template} returned {resp_b.status_code}: {resp_b.text}"
            )
            if method in {"GET", "DELETE"}:
                assert resp_b.status_code in {403, 404}, f"{method} {template} returned {resp_b.status_code}"

            # Revoked member -> Firm A must never succeed or 500.
            resp_rev = client.request(method, url_a, headers=revoked_a, **kwargs)
            assert resp_rev.status_code in {403, 404, 422}, (
                f"Revoked {method} {template} returned {resp_rev.status_code}: {resp_rev.text}"
            )
            if method in {"GET", "DELETE"}:
                assert resp_rev.status_code in {403, 404}, f"{method} {template} returned {resp_rev.status_code}"

            # Suspended Firm C rejects all non-suspension writes.
            if method in {"POST", "PATCH", "PUT", "DELETE"} and template != "/api/workspaces/{organization_id}/suspension":
                url_c = _materialize_path(template, org_c)
                resp_c = client.request(method, url_c, headers=owner_c, **kwargs)
                assert resp_c.status_code in {403, 404, 422}, (
                    f"Suspended write {method} {template} returned {resp_c.status_code}: {resp_c.text}"
                )

        # Verify representative write endpoints with valid payloads also return 403/404 for cross-tenant & suspended.
        valid_writes = [
            ("POST", f"/api/workspaces/{org_a}/contacts", {"full_name": "Probe Contact", "email": "probe@example.test"}),
            ("POST", f"/api/workspaces/{org_a}/services", {"code": "PROBE", "name": "Probe Service"}),
            ("POST", f"/api/workspaces/{org_a}/exports", {}),
            ("POST", f"/api/workspaces/{org_a}/ai/ask", {"question": "What are the firm hours?"}),
        ]
        for method, url, payload in valid_writes:
            assert client.request(method, url, headers=owner_b, json=payload).status_code in {403, 404}
            assert client.request(method, url, headers=revoked_a, json=payload).status_code in {403, 404}

        assert client.post(
            f"/api/workspaces/{org_c}/contacts",
            headers=owner_c,
            json={"full_name": "Suspended Contact", "email": "susp@example.test"},
        ).status_code in {403, 404}
