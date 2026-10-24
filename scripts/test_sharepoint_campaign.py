"""Upload synthetic fixtures to the configured campaign test folder and verify bytes.

Run: python -m scripts.test_sharepoint_campaign --pdf .local/refusal-inspection-preview.pdf
The PDF must be a synthetic test fixture. Does not enable automatic document filing.
"""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from apps.api.modules.provider_clients import SharePointClient


async def main(pdf_path: Path):
    root = Path(__file__).resolve().parents[1]
    values = dotenv_values(root / ".env", interpolate=False)
    path = values["SHAREPOINT_CAMPAIGN_TEST_PATH"]
    if not path.endswith("/003-Mahad/SAK OS Campaign Testing") or ".." in path:
        raise ValueError("Destination must be the authorised campaign-testing folder")
    sp = SharePointClient(values["COMPOSIO_API_KEY"], values["COMPOSIO_SHAREPOINT_ACCOUNT_ID"],
                         values["SHAREPOINT_SITE_NAME"], path)
    drive, folder_id = values["SHAREPOINT_PILOT_DRIVE_ID"], values["SHAREPOINT_CAMPAIGN_TEST_FOLDER_ID"]
    # Validate the configured item ID against the known path before writing.
    parent = values["SHAREPOINT_CAMPAIGN_TEST_PARENT_ID"]
    folder = await sp.find_child(drive, parent, "SAK OS Campaign Testing")
    if not folder or folder.get("id") != folder_id or "folder" not in folder:
        raise ValueError("Test-folder identity does not match its approved parent")
    marker = uuid4().hex[:12]
    pdf = pdf_path.read_bytes()
    if not pdf.startswith(b"%PDF") or len(pdf) > 1_000_000:
        raise ValueError("Use a small synthetic PDF fixture")
    fixtures = {f"connectivity-{marker}.txt": f"SAK OS synthetic SharePoint round-trip test. Marker: {marker}\nNo client data.\n".encode(),
                f"synthetic-inspection-{marker}.pdf": pdf}
    report = {"folder_url": folder["webUrl"], "files": []}
    for name, original in fixtures.items():
        item = await sp.upload_new_file(drive, folder_id, name, original)
        listed = await sp.find_child(drive, folder_id, name)
        if not listed or listed["id"] != item["id"]:
            raise ValueError("Uploaded file could not be independently listed")
        result = await sp.composio.execute("SHARE_POINT_DOWNLOAD_FILE_BY_SERVER_RELATIVE_URL", {
            "site_name": sp.site_name, "server_relative_url": f"/sites/{sp.site_name}/{path.strip('/')}/{name}"})
        content = result.get("content") if isinstance(result, dict) else None
        if isinstance(content, dict) and isinstance(content.get("s3url"), str):
            location = urlsplit(content["s3url"])
            if location.scheme != "https" or not (location.hostname or "").endswith((".amazonaws.com", ".r2.cloudflarestorage.com")):
                raise ValueError("Unexpected Composio download destination")
            async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
                response = await client.get(content["s3url"])
                response.raise_for_status()
                downloaded = response.content
        elif isinstance(content, str) and name.endswith(".txt"):
            downloaded = content.encode()
        else:
            raise ValueError("Download did not contain a supported file result")
        if downloaded != original:
            raise ValueError("Retrieved bytes differ from the uploaded fixture")
        report["files"].append({"name": name, "url": listed["webUrl"], "bytes": len(original),
                                "sha256": hashlib.sha256(original).hexdigest(), "verified": True})
    (root / ".local" / "sharepoint-campaign-test-result.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    try:
        asyncio.run(main(parser.parse_args().pdf))
    except httpx.HTTPError:
        raise SystemExit("SharePoint fixture download failed; signed URL omitted from logs") from None
