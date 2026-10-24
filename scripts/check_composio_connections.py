"""Read-only production credential check for the synthetic intake connections."""

import asyncio
import os
import sys

from apps.api.modules.provider_clients import ComposioClient, ProviderError


async def main() -> int:
    key = os.getenv("COMPOSIO_API_KEY")
    asana_account = os.getenv("COMPOSIO_ASANA_ACCOUNT_ID")
    sharepoint_account = os.getenv("COMPOSIO_SHAREPOINT_ACCOUNT_ID")
    project = os.getenv("ASANA_INTAKE_PROJECT_GID")
    drive = os.getenv("SHAREPOINT_PILOT_DRIVE_ID")
    parent = os.getenv("SHAREPOINT_PILOT_PARENT_ITEM_ID")
    if not all((key, asana_account, sharepoint_account, project, drive, parent)):
        print("Missing Composio connection or pilot target configuration.")
        return 2
    try:
        asana = await ComposioClient(key, asana_account).execute(
            "ASANA_GET_A_PROJECT", {"project_gid": project})
        project_data = asana.get("data") if isinstance(asana.get("data"), dict) else asana
        if project_data.get("gid") != project:
            raise ProviderError("Asana project ID did not match", retryable=False)
        sharepoint = await ComposioClient(key, sharepoint_account).execute(
            "SHARE_POINT_LIST_DRIVE_CHILDREN",
            {"drive_id": drive, "folder_id": parent, "top": 1, "select": "id,name,folder"})
        if not isinstance(sharepoint.get("value"), list):
            raise ProviderError("SharePoint folder listing was not returned", retryable=False)
    except ProviderError as exc:
        print(f"Connection check failed: {exc}")
        return 1
    print("Asana project and SharePoint pilot folder are readable through Composio.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
