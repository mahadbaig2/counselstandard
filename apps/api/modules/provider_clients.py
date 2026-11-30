"""Provider operations routed through project-scoped Composio connections."""

from __future__ import annotations

import base64
from urllib.parse import quote, urlparse

import httpx


class ProviderError(Exception):
    def __init__(self, message: str, *, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


class ComposioClient:
    BASE = "https://backend.composio.dev/api/v3.1/tools/execute"
    ACCOUNT_BASE = "https://backend.composio.dev/api/v3.1/connected_accounts"

    def __init__(self, api_key: str, account_id: str):
        self.api_key, self.account_id = api_key, account_id
        self._entity_id: str | None = None

    async def _account_entity_id(self, client: httpx.AsyncClient, toolkit: str) -> str:
        if self._entity_id:
            return self._entity_id
        response = await client.get(
            f"{self.ACCOUNT_BASE}/{self.account_id}",
            headers={"x-api-key": self.api_key},
        )
        if response.status_code >= 400:
            raise ProviderError(
                f"Composio connected account returned HTTP {response.status_code}",
                retryable=response.status_code in {408, 409, 429} or response.status_code >= 500,
            )
        try:
            account = response.json()
        except ValueError as exc:
            raise ProviderError("Composio connected account returned invalid JSON") from exc
        if (not isinstance(account, dict) or account.get("id") != self.account_id or
                account.get("status") != "ACTIVE" or
                (account.get("toolkit") or {}).get("slug") != toolkit or
                not isinstance(account.get("user_id"), str) or not account["user_id"]):
            raise ProviderError("Composio connected account is not active for this toolkit",
                                retryable=False)
        self._entity_id = account["user_id"]
        return self._entity_id

    async def execute(self, slug: str, arguments: dict) -> dict | list | str:
        if not slug or not all(c.isupper() or c.isdigit() or c == "_" for c in slug):
            raise ProviderError("Invalid Composio tool", retryable=False)
        if slug.startswith("ASANA_"):
            version = "20261008_00"
            toolkit = "asana"
        elif slug.startswith("SHARE_POINT_"):
            version = "20261009_00"
            toolkit = "share_point"
        else:
            raise ProviderError("Unapproved Composio toolkit", retryable=False)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                entity_id = await self._account_entity_id(client, toolkit)
                response = await client.post(
                    f"{self.BASE}/{slug}", headers={"x-api-key": self.api_key},
                    json={"connected_account_id": self.account_id, "entity_id": entity_id,
                          "version": version,
                          "arguments": arguments},
                )
        except httpx.HTTPError as exc:
            raise ProviderError("Composio is temporarily unreachable") from exc
        if response.status_code >= 400:
            raise ProviderError(
                f"Composio returned HTTP {response.status_code} for {slug}",
                retryable=response.status_code in {408, 409, 429} or response.status_code >= 500,
            )
        try:
            body = response.json()
        except ValueError as exc:
            raise ProviderError("Composio returned invalid JSON") from exc
        if not isinstance(body, dict) or body.get("successful") is not True:
            data = body.get("data") if isinstance(body, dict) else None
            status = data.get("status_code") if isinstance(data, dict) else None
            raise ProviderError(
                f"Composio tool {slug} failed" + (f" (HTTP {status})" if status else ""),
                retryable=status is None or status in {408, 409, 429} or
                (isinstance(status, int) and status >= 500),
            )
        data = body.get("data")
        if not isinstance(data, (dict, list, str)):
            raise ProviderError(f"Composio tool {slug} returned an unexpected result")
        return data


class AsanaClient:
    TASK_FIELDS = ["gid", "name", "notes", "created_at", "created_by", "modified_at", "completed",
                   "due_at", "assignee", "assignee.gid", "permalink_url", "memberships.project",
                   "memberships.section", "custom_fields"]

    def __init__(self, api_key: str, account_id: str):
        self.composio = ComposioClient(api_key, account_id)

    async def get_task(self, task_gid: str) -> dict:
        result = await self.composio.execute("ASANA_GET_A_TASK", {
            "task_gid": task_gid, "opt_fields": self.TASK_FIELDS,
        })
        task = result.get("data") if isinstance(result, dict) else None
        if not isinstance(task, dict) or task.get("gid") != task_gid:
            raise ProviderError("Composio returned an unexpected Asana task", retryable=False)
        return task

    async def list_project_tasks(self, project_gid: str) -> list[dict]:
        tasks, offset = [], None
        for _ in range(10):
            args = {"project_gid": project_gid, "limit": 100,
                    "opt_fields": ["gid", "created_at", "modified_at"]}
            if offset:
                args["offset"] = offset
            result = await self.composio.execute("ASANA_GET_TASKS_FROM_A_PROJECT", args)
            page = result.get("data") if isinstance(result, dict) else None
            if not isinstance(page, list):
                raise ProviderError("Composio returned an unexpected Asana task list")
            tasks.extend(page)
            offset = (result.get("next_page") or {}).get("offset")
            if not offset:
                return tasks
        raise ProviderError("Asana project exceeds the pilot reconciliation limit", retryable=False)

    async def list_sections(self, project_gid: str) -> list[dict]:
        sections, offset = [], None
        for _ in range(10):
            args = {"project_gid": project_gid, "limit": 100}
            if offset:
                args["offset"] = offset
            result = await self.composio.execute("ASANA_GET_SECTIONS_IN_PROJECT", args)
            page = result.get("data") if isinstance(result, dict) else None
            if not isinstance(page, list):
                raise ProviderError("Unexpected Asana section list")
            sections.extend(page)
            offset = (result.get("next_page") or {}).get("offset")
            if not offset:
                return sections
        raise ProviderError("Too many Asana sections", retryable=False)

    async def find_work_task(self, project_gid: str, marker: str) -> dict | None:
        """Search the entire approved project before creating or retrying a task."""
        matches, offset = [], None
        for _ in range(10):
            args = {"project_gid": project_gid, "limit": 100,
                    "opt_fields": ["gid", "notes"]}
            if offset:
                args["offset"] = offset
            result = await self.composio.execute("ASANA_GET_TASKS_FROM_A_PROJECT", args)
            page = result.get("data") if isinstance(result, dict) else None
            if not isinstance(page, list):
                raise ProviderError("Composio returned an unexpected Asana task list")
            matches.extend(task for task in page if marker in (task.get("notes") or ""))
            offset = (result.get("next_page") or {}).get("offset")
            if not offset:
                if len(matches) > 1:
                    raise ProviderError("Multiple Asana tasks carry the same CRM work marker", retryable=False)
                return await self.get_task(matches[0]["gid"]) if matches else None
        raise ProviderError("Asana project exceeds the pilot reconciliation limit", retryable=False)

    async def create_work_task(self, project_gid: str, name: str, notes: str,
                               assignee_gid: str, due_at: str) -> dict:
        result = await self.composio.execute("ASANA_CREATE_A_TASK", {"data": {
            "name": name, "notes": notes, "assignee": assignee_gid,
            "due_at": due_at, "projects": [project_gid],
        }})
        task = result.get("data") if isinstance(result, dict) else None
        gid = task.get("gid") if isinstance(task, dict) else None
        if not isinstance(gid, str) or not gid.isdigit():
            raise ProviderError("Asana create returned no task ID; retry will search the work marker")
        return await self.get_task(gid)

    async def set_crm_reference(self, task_gid: str, project_gid: str, field_gid: str, display_id: str) -> None:
        task = await self.get_task(task_gid)
        projects = {m.get("project", {}).get("gid") for m in task.get("memberships") or []}
        if project_gid not in projects:
            raise ProviderError("Asana task is outside the approved test project", retryable=False)
        await self.composio.execute("ASANA_UPDATE_A_TASK", {
            "task_gid": task_gid, "data": {"custom_fields": {field_gid: display_id}},
        })

    async def append_test_crm_reference(
        self, task_gid: str, project_gid: str, form_signature: str, display_id: str,
        form_name: str = "TEST - Lead intake v1",
    ) -> None:
        task = await self.get_task(task_gid)
        projects = {m.get("project", {}).get("gid") for m in task.get("memberships") or []}
        notes = task.get("notes") or ""
        if (project_gid not in projects or not task.get("name", "").startswith("TEST-") or
                task.get("created_by", "missing") is not None or
                f"This task was submitted through {form_name}" not in notes or
                form_signature not in notes):
            raise ProviderError("Asana task is not a verified test-form submission", retryable=False)
        label = "Counsel Standard CRM reference:"
        reference = f"{label} {display_id}"
        if reference in notes:
            return
        if label in notes:
            raise ProviderError("Asana task already has a different CRM reference", retryable=False)
        await self.composio.execute("ASANA_UPDATE_A_TASK", {
            "task_gid": task_gid, "data": {"notes": notes.rstrip() + "\n\n" + reference},
        })

    async def get_attachments(self, task_gid: str) -> list[dict]:
        result = await self.composio.execute("ASANA_GET_TASK_ATTACHMENTS", {
            "parent_gid": task_gid, "limit": 100,
            "opt_fields": ["gid", "name", "resource_subtype", "size", "parent"],
        })
        attachments = result.get("data") if isinstance(result, dict) else None
        if not isinstance(attachments, list):
            raise ProviderError("Composio returned an unexpected attachment list")
        if result.get("next_page"):
            raise ProviderError("Attachment list needs pagination before syncing", retryable=False)
        return attachments

    async def get_attachment(self, attachment_gid: str) -> dict:
        result = await self.composio.execute("ASANA_GET_ATTACHMENT", {
            "attachment_gid": attachment_gid,
            "opt_fields": "gid,name,resource_subtype,download_url,size,parent.gid",
        })
        attachment = result.get("data") if isinstance(result, dict) else None
        if not isinstance(attachment, dict) or attachment.get("gid") != attachment_gid:
            raise ProviderError("Composio returned an unexpected Asana attachment", retryable=False)
        return attachment

    async def download_attachment(self, attachment: dict, max_bytes: int = 10_000_000) -> bytes:
        # The short-lived content URL carries no provider credential from the app.
        if attachment.get("resource_subtype") != "asana" or not attachment.get("download_url"):
            raise ProviderError("External attachments require manual review", retryable=False)
        size = attachment.get("size")
        if not isinstance(size, int) or size < 0 or size > max_bytes:
            raise ProviderError("Attachment size is missing or exceeds the pilot limit", retryable=False)
        url = attachment["download_url"]
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or not (
            parsed.hostname == "app.asana.com" or parsed.hostname.endswith(".amazonaws.com")
        ):
            raise ProviderError("Unexpected Asana attachment host", retryable=False)
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=False) as client:
                async with client.stream("GET", url) as response:
                    if response.status_code >= 400:
                        raise ProviderError(f"Asana attachment returned HTTP {response.status_code}",
                                            retryable=response.status_code >= 500 or response.status_code in {408, 429})
                    if response.is_redirect:
                        raise ProviderError("Unexpected attachment redirect", retryable=False)
                    content = bytearray()
                    async for part in response.aiter_bytes():
                        content.extend(part)
                        if len(content) > max_bytes:
                            raise ProviderError("Attachment exceeds the pilot limit", retryable=False)
        except httpx.HTTPError as exc:
            raise ProviderError("Asana attachment is temporarily unreachable") from exc
        if len(content) != size:
            raise ProviderError("Attachment size changed during download")
        return bytes(content)


class SharePointClient:
    def __init__(self, api_key: str, account_id: str, site_name: str, parent_path: str):
        self.composio = ComposioClient(api_key, account_id)
        self.site_name, self.parent_path = site_name, parent_path

    async def read_approved_text(self, server_relative_url: str) -> str:
        """Read one allowlisted text document; callers decide whether to approve it."""
        if (not server_relative_url.startswith("/") or ".." in server_relative_url or
                not server_relative_url.lower().endswith((".txt", ".md"))):
            raise ProviderError("Knowledge source must be a SharePoint text file", retryable=False)
        result = await self.composio.execute("SHARE_POINT_DOWNLOAD_FILE_BY_SERVER_RELATIVE_URL", {
            "site_name": self.site_name, "server_relative_url": server_relative_url,
        })
        text = result if isinstance(result, str) else result.get("content") if isinstance(result, dict) else None
        if (not isinstance(text, str) or not text.strip() or
                text.strip().lower().startswith(("https://", "http://", "data:")) or
                len(text.encode("utf-8")) > 200_000):
            raise ProviderError("SharePoint text download needs review; no usable text was returned", retryable=False)
        return text

    async def find_child(self, drive_id: str, parent_id: str, name: str) -> dict | None:
        result = await self.composio.execute("SHARE_POINT_LIST_DRIVE_CHILDREN", {
            "drive_id": drive_id, "folder_id": parent_id, "top": 200,
            "select": "id,name,webUrl,folder,file",
        })
        if not isinstance(result, dict) or not isinstance(result.get("value"), list):
            raise ProviderError("Composio returned an unexpected SharePoint listing")
        if result.get("@odata.nextLink"):
            raise ProviderError("SharePoint folder listing needs pagination", retryable=False)
        return next((item for item in result["value"] if item.get("name") == name), None)

    async def ensure_folder(self, drive_id: str, parent_id: str, name: str) -> dict:
        existing = await self.find_child(drive_id, parent_id, name)
        if existing:
            if "folder" not in existing:
                raise ProviderError("A non-folder item already uses the enquiry folder name", retryable=False)
            return existing
        path = self.parent_path.strip("/")
        if (self.site_name != "Masterdraft" or
                not path.startswith("Shared Documents/") or
                not path.endswith("/Counsel Standard Intake Pilot - Synthetic")):
            raise ProviderError("SharePoint pilot path is not configured safely", retryable=False)
        relative_path = "/".join(quote(part, safe="") for part in path[len("Shared Documents/"):].split("/"))
        try:
            await self.composio.execute("SHARE_POINT_SHAREPOINT_CREATE_FOLDER", {
                "site_name": self.site_name, "document_library": "Shared Documents",
                "relative_path": relative_path, "folder_name": name,
            })
        except ProviderError as exc:
            found = await self.find_child(drive_id, parent_id, name)
            if found and "folder" in found:
                return found
            raise exc
        found = await self.find_child(drive_id, parent_id, name)
        if not found or "folder" not in found:
            raise ProviderError("SharePoint folder creation is not yet visible")
        return found

    async def upload_new_file(self, drive_id: str, folder_id: str, name: str, content: bytes, *, check_existing: bool = True) -> dict:
        if check_existing and await self.find_child(drive_id, folder_id, name):
            raise ProviderError("A SharePoint file already uses this attachment ID; review before linking", retryable=False)
        result = await self.composio.execute("SHARE_POINT_UPLOAD_LARGE_FILE", {
            "drive_id": drive_id, "parent_item_id": folder_id, "relative_item_path": "",
            "file_name": name, "content_base64": base64.b64encode(content).decode("ascii"),
            "conflict_behavior": "fail", "site_name": self.site_name,
        })
        item = result.get("data") if isinstance(result.get("data"), dict) else result
        if not item.get("id") and check_existing:
            item = await self.find_child(drive_id, folder_id, name)
        if not item or not item.get("id"):
            raise ProviderError("SharePoint upload result has no item ID")
        return item
