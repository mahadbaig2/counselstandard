"""Synchronise selected production settings from the ignored project .env.

Run through ``npm run env:sync``. Values are passed by stdin or a temporary
private file, never on a command line or in this program's output.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".env"
RAILWAY_PROJECT = "70363f30-e69a-4858-b226-f65d3cb4bc53"
RAILWAY_SERVICE = "0949e8c1-3f4e-424b-a3c2-c80e6f3f44d2"
RAILWAY_ENVIRONMENT = "9d0cd2a7-c776-469e-9eca-4caa7883b10e"
VERCEL_PROJECT = "prj_dzAdlGwQHLTLCgsERF2XyA0qVaYL"
MODAL_SECRET = "sak-os-ocr"
PILOT_ASANA_PROJECT = "1219479760596050"

RAILWAY_KEYS = frozenset({
    "PUSH_ENABLED", "PUSH_VAPID_PRIVATE_KEY", "PUSH_VAPID_PUBLIC_KEY", "PUSH_VAPID_SUBJECT",
    "WEBSITE_INTAKE_ENABLED", "WEBSITE_INTAKE_TOKEN", "WEBSITE_GREETING_TEMPLATE", "WEBSITE_GREETING_ENABLED",
    "WEBSITE_GREETING_LANGUAGE", "WEBSITE_GREETING_BODY", "WEBSITE_RETRY_URL", "WEBSITE_RETRY_TOKEN",
    "WHATSAPP_PUBLIC_INTAKE_ENABLED",
    "REFUSAL_INSPECTION_ENABLED", "REFUSAL_CAMPAIGN_IDS", "META_MARKETING_ACCESS_TOKEN", "REFUSAL_CAMPAIGN_AD_IDS", "REFUSAL_INSPECTION_DELAY_MINUTES",
    "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_SECRET_KEY",
    "COMPOSIO_API_KEY", "COMPOSIO_ASANA_ACCOUNT_ID", "COMPOSIO_SHAREPOINT_ACCOUNT_ID",
    "COMPOSIO_WEBHOOK_SECRET", "COMPOSIO_ASANA_TRIGGER_SLUG",
    "KNOWLEDGE_SHAREPOINT_PATHS", "SHAREPOINT_SITE_NAME", "SHAREPOINT_PILOT_PARENT_PATH",
    "SHAREPOINT_PILOT_DRIVE_ID", "SHAREPOINT_PILOT_PARENT_ITEM_ID",
    "SHAREPOINT_WHATSAPP_SYNC_ENABLED", "SHAREPOINT_CAMPAIGN_TEST_FOLDER_ID", "SHAREPOINT_CAMPAIGN_TEST_PATH", "SHAREPOINT_CAMPAIGN_TEST_PARENT_ID",
    "ASANA_INTAKE_PROJECT_GID", "ASANA_WEBHOOK_ROUTE_TOKEN", "ASANA_FORM_FIELD_MAP",
    "ASANA_FORM_SECTION_GID", "ASANA_FORM_ORIGIN_FIELD_GID", "ASANA_FORM_ORIGIN_VALUE",
    "ASANA_FORM_ORIGIN_SIGNATURE", "ASANA_QUALIFICATION_FORM_SIGNATURE",
    "ASANA_CRM_ID_FIELD_GID", "ASANA_INTAKE_START_AT", "ASANA_RECONCILIATION_SECONDS",
    "ASANA_INTAKE_OWNER_ID", "INTAKE_FIRST_CONTACT_MINUTES", "ASANA_WORK_ASSIGNEE_MAP", "ASANA_STAGE_SECTION_MAP",
    "AI_MODEL_API_URL", "AI_MODEL_API_KEY", "AI_MODEL_NAME", "AI_MODEL_REASONING_EFFORT", "AI_MODEL_COMPLETION_TOKENS",
    "RAG_ENABLED", "RAG_MOCK_ENABLED", "EMBEDDING_API_URL", "EMBEDDING_API_KEY", "EMBEDDING_MODEL", "RAG_MIN_SIMILARITY",
    "AGENT_CONTROL_ENABLED", "AGENT_ROUTING_ENABLED", "AGENT_AUTO_REPLY_ENABLED", "AGENT_AUTO_REPLY_START_AT", "AGENT_CHECKPOINT_ENABLED",
    "BAIDU_OCR_ENABLED", "CPU_OCR_ENABLED", "CPU_OCR_LANGUAGES",
    "BAIDU_OCR_WORKER_URL", "BAIDU_OCR_WORKER_TOKEN", "BAIDU_OCR_MAX_PAGES",
    "META_APP_ID", "META_WEBHOOK_APP_SECRET", "META_WEBHOOK_VERIFY_TOKEN",
    "META_WORKFLOW_DISPATCH_TOKEN", "META_ACCESS_TOKEN", "META_GRAPH_API_VERSION", "META_OUTBOUND_ENABLED",
    "WHATSAPP_PILOT_PHONE_NUMBER_ID", "WHATSAPP_PILOT_SENDER_WA_ID", "WHATSAPP_PILOT_ADDITIONAL_SENDERS",
})
VERCEL_KEYS = frozenset({"META_WEBHOOK_APP_SECRET", "META_WEBHOOK_VERIFY_TOKEN",
                         "META_WORKFLOW_DISPATCH_TOKEN"})
PLACEHOLDERS = ("change-me", "your-key", "placeholder", "example-key", "paste-")


def command(name: str) -> str:
    executable = shutil.which(name + (".cmd" if os.name == "nt" else ""))
    if not executable:
        raise RuntimeError(f"{name} CLI is not installed")
    return executable


def run(args: list[str], *, input_text: str | None = None) -> str:
    result = subprocess.run(args, cwd=ROOT, input=input_text, capture_output=True,
                            text=True, encoding="utf-8", check=False)
    if result.returncode:
        # CLIs may echo submitted values on error; do not forward their output.
        raise RuntimeError(f"{Path(args[0]).stem} command failed (exit {result.returncode})")
    return result.stdout


def read_source(path: Path = SOURCE) -> dict[str, str]:
    if not path.is_file() or path.is_symlink():
        raise ValueError("The ignored project .env file is missing or is a symlink")
    if not path.resolve().is_relative_to(ROOT):
        raise ValueError("The env file must stay inside this project")
    return {key: value for key, value in dotenv_values(path, interpolate=False).items()
            if isinstance(value, str) and value.strip()}


def plan(values: dict[str, str]) -> dict[str, dict[str, str]]:
    railway = {key: values[key] for key in RAILWAY_KEYS if key in values}
    # Local development can use SQLite while the hosted graph uses PostgreSQL.
    if values.get("RAILWAY_AGENT_CHECKPOINT_ENABLED"):
        railway["AGENT_CHECKPOINT_ENABLED"] = values["RAILWAY_AGENT_CHECKPOINT_ENABLED"]
    openai_key = values.get("OPENAI_API_KEY")
    if openai_key and railway.get("AI_MODEL_API_KEY") not in (None, openai_key):
        raise ValueError("OPENAI_API_KEY and AI_MODEL_API_KEY differ; keep just one")
    if openai_key:
        railway["AI_MODEL_API_KEY"] = openai_key
    # Hold Meta credentials at Railway until the separate callback publication
    # gate. Storing them in .env must not silently expose them to Vercel.
    vercel = ({key: values[key] for key in VERCEL_KEYS if key in values}
              if values.get("META_VERCEL_WEBHOOK_ENABLED", "false").lower() == "true" else {})
    if values.get("VERCEL_API_BASE_URL"):
        vercel["API_BASE_URL"] = values["VERCEL_API_BASE_URL"]
    modal = {}
    if values.get("BAIDU_OCR_WORKER_TOKEN"):
        modal["OCR_WORKER_TOKEN"] = values["BAIDU_OCR_WORKER_TOKEN"]
    for key in ("HF_TOKEN", "BAIDU_OCR_MODEL_REVISION"):
        if values.get(key):
            modal[key] = values[key]
    for target in (railway, vercel, modal):
        for key, value in target.items():
            if any(marker in value.lower() for marker in PLACEHOLDERS):
                raise ValueError(f"{key} looks like a placeholder")
            if "\x00" in value or "\r" in value or "\n" in value:
                raise ValueError(f"{key} must be a single-line value")
    if railway.get("ASANA_INTAKE_PROJECT_GID", PILOT_ASANA_PROJECT) != PILOT_ASANA_PROJECT:
        raise ValueError("Asana sync is limited to the approved test project")
    if any(railway.get(key) for key in ("META_WEBHOOK_APP_SECRET", "META_ACCESS_TOKEN")):
        if railway.get("META_APP_ID") != "1626907418837244":
            raise ValueError("Meta credentials must be labelled for the SAK OS Intake Pilot app")
    if values.get("SHAREPOINT_SYNC_ENABLED", "false").lower() == "true":
        raise ValueError("SharePoint writes are outside the approved pilot")
    if values.get("META_VERCEL_WEBHOOK_ENABLED", "false").lower() == "true":
        raise ValueError("Meta callback publication is a separate manual gate")
    additional = {item.strip() for item in values.get("WHATSAPP_PILOT_ADDITIONAL_SENDERS", "").split(",") if item.strip()}
    if not additional.issubset({"923406096993"}):
        raise ValueError("Additional recipients are limited to the approved second pilot contact")
    public_intake = values.get("WHATSAPP_PUBLIC_INTAKE_ENABLED", "false").lower() == "true"
    phone_id = values.get("WHATSAPP_PILOT_PHONE_NUMBER_ID", "")
    if public_intake and (not phone_id.isdigit() or phone_id == "1380844311777429"):
        raise ValueError("Public intake requires a real WhatsApp business number, not the Meta test number")
    if values.get("META_OUTBOUND_ENABLED", "false").lower() == "true":
        if (values.get("AGENT_CONTROL_ENABLED", "false").lower() != "true" or
                (not public_intake and phone_id != "1380844311777429") or
                values.get("WHATSAPP_PILOT_SENDER_WA_ID") != "923181212059" or
                values.get("META_APP_ID") != "1626907418837244" or
                not values.get("META_ACCESS_TOKEN") or not values.get("META_GRAPH_API_VERSION")):
            raise ValueError("Outbound needs the approved test number, recipient and supervision configuration")
    if values.get("BAIDU_OCR_ENABLED", "false").lower() == "true":
        if not all(railway.get(key) for key in ("BAIDU_OCR_WORKER_URL", "BAIDU_OCR_WORKER_TOKEN")):
            raise ValueError("OCR activation needs the worker URL and shared token in .env")
    if values.get("CPU_OCR_ENABLED", "false").lower() == "true":
        if values.get("AGENT_CONTROL_ENABLED", "false").lower() != "true" or not all(
            railway.get(key) for key in ("META_ACCESS_TOKEN", "META_GRAPH_API_VERSION",
                                         "WHATSAPP_PILOT_PHONE_NUMBER_ID", "WHATSAPP_PILOT_SENDER_WA_ID")
        ):
            raise ValueError("Pilot CPU OCR needs the control centre and Meta media access in .env")
    if values.get("AGENT_ROUTING_ENABLED", "false").lower() == "true":
        if not all(railway.get(key) for key in ("AI_MODEL_API_URL", "AI_MODEL_API_KEY", "AI_MODEL_NAME")):
            raise ValueError("Agent activation needs model URL, key and name in .env")
    for key in ("AI_MODEL_API_URL", "BAIDU_OCR_WORKER_URL"):
        if railway.get(key) and not railway[key].startswith("https://"):
            raise ValueError(f"{key} must use HTTPS")
    if vercel.get("API_BASE_URL"):
        backend = urlsplit(vercel["API_BASE_URL"])
        if (backend.scheme != "https" or backend.hostname != "sakos-production.up.railway.app" or
                backend.username or backend.password or backend.query or backend.fragment or backend.path not in {"", "/"}):
            raise ValueError("VERCEL_API_BASE_URL must be the Railway HTTPS backend origin")
    if modal and not modal.get("OCR_WORKER_TOKEN"):
        raise ValueError("A Modal OCR secret needs BAIDU_OCR_WORKER_TOKEN in .env")
    return {"railway": railway, "vercel": vercel, "modal": modal}


def preflight(targets: dict[str, dict[str, str]]) -> dict[str, str]:
    destinations = {}
    if targets["railway"]:
        railway = command("railway")
        status = json.loads(run([railway, "status", "--json"]))
        if status.get("id") != RAILWAY_PROJECT:
            raise RuntimeError("Linked Railway project does not match SAK OS")
        remote = json.loads(run([railway, "variables", "--json", "-p", RAILWAY_PROJECT,
                                 "-s", RAILWAY_SERVICE, "-e", RAILWAY_ENVIRONMENT]))
        try:
            sys.path.insert(0, str(ROOT))
            from apps.api.core.config import load_settings
            load_settings({**remote, **targets["railway"]})
        except ValueError as exc:
            raise RuntimeError("Combined Railway configuration failed application validation") from exc
        destinations["railway"] = railway
    if targets["vercel"]:
        vercel = command("vercel")
        project = json.loads(run([vercel, "project", "inspect", "--json", "--non-interactive"]))
        if project.get("id") != VERCEL_PROJECT:
            raise RuntimeError("Linked Vercel project does not match SAK OS")
        deployment = json.loads(run([vercel, "inspect", "https://sak-os.vercel.app", "--json"]))
        if deployment.get("target") != "production" or deployment.get("readyState") != "READY":
            raise RuntimeError("The current Vercel production deployment is not ready")
        destinations["vercel"] = vercel
    if targets["modal"]:
        modal = ROOT / ".venv" / ("Scripts/modal.exe" if os.name == "nt" else "bin/modal")
        if not modal.is_file():
            raise RuntimeError("Modal CLI is missing; install requirements-ops.txt")
        run([str(modal), "token", "info"])
        destinations["modal"] = str(modal)
    return destinations


def vercel_current(vercel: str) -> dict[str, str]:
    """Read production values privately so an unchanged sync never redeploys."""
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", prefix="sak-vercel-",
                                         suffix=".env", delete=False)
    try:
        os.chmod(handle.name, 0o600)
        handle.close()
        run([vercel, "env", "pull", handle.name, "--environment", "production",
             "--project", VERCEL_PROJECT, "--yes"])
        return {key: value for key, value in dotenv_values(handle.name, interpolate=False).items()
                if isinstance(value, str)}
    finally:
        handle.close()
        Path(handle.name).unlink(missing_ok=True)


def modal_worker_deployed(apps: list[dict[str, str]]) -> bool:
    return any(item.get("description") == MODAL_SECRET and item.get("state") == "deployed"
               for item in apps)


def apply(targets: dict[str, dict[str, str]], destinations: dict[str, str]) -> None:
    railway = destinations.get("railway")
    vercel = destinations.get("vercel")
    vercel_changed = {}
    if vercel:
        existing = vercel_current(vercel)
        vercel_changed = {k: v for k, v in targets["vercel"].items() if existing.get(k) != v}
    current = {}
    if railway:
        current = json.loads(run([railway, "variables", "--json", "-p", RAILWAY_PROJECT,
                                  "-s", RAILWAY_SERVICE, "-e", RAILWAY_ENVIRONMENT]))
    changed = {k: v for k, v in targets["railway"].items() if current.get(k) != v}
    if (current.get("BAIDU_OCR_ENABLED") == "true" and
            "BAIDU_OCR_WORKER_TOKEN" in changed):
        raise RuntimeError("Live OCR token rotation needs a planned cutover")
    modal = destinations.get("modal")
    if modal:
        # Install the worker's shared credential before the Railway backend
        # can use it. The existing live-token guard above prevents rotation.
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", prefix="sak-ocr-",
                                             suffix=".env", delete=False)
        try:
            os.chmod(handle.name, 0o600)
            for key, value in sorted(targets["modal"].items()):
                handle.write(f"{key}={json.dumps(value)}\n")
            handle.close()
            run([modal, "secret", "create", MODAL_SECRET, "--from-dotenv", handle.name, "--force"])
            apps = json.loads(run([modal, "app", "list", "--json"]))
            if modal_worker_deployed(apps):
                run([modal, "app", "rollover", MODAL_SECRET])
        finally:
            handle.close()
            Path(handle.name).unlink(missing_ok=True)
        print(f"Modal: {len(targets['modal'])} setting(s) updated in {MODAL_SECRET}")
    if railway:
        # Stage Railway values before deploying; switches are written last.
        ordinary = sorted(k for k in changed if not k.endswith("_ENABLED"))
        switches = sorted(k for k in changed if k.endswith("_ENABLED"))
        for key in ordinary + switches:
            run([railway, "variable", "set", key, "--stdin", "--skip-deploys",
                 "-p", RAILWAY_PROJECT, "-s", RAILWAY_SERVICE,
                 "-e", RAILWAY_ENVIRONMENT], input_text=changed[key])
        if changed:
            # Redeploy from the GitHub source so Railway reads railway.toml and
            # the API Dockerfile. Reusing an old CLI snapshot can select
            # Railpack, which cannot find this monorepo's start command.
            run([railway, "redeploy", "--from-source", "-y", "-p", RAILWAY_PROJECT,
                 "-s", RAILWAY_SERVICE, "-e", RAILWAY_ENVIRONMENT])
        print(f"Railway: {len(changed)} variable(s) updated; " + ("redeployed" if changed else "already current"))
    if vercel:
        for key, value in sorted(vercel_changed.items()):
            run([vercel, "env", "add", key, "production", "--force", "--yes",
                 "--type", "secret" if key != "API_BASE_URL" else "config"], input_text=value)
        # An env edit does not alter running Vercel functions. Redeploy the
        # current production build only when Vercel's own settings changed.
        if vercel_changed:
            deployment = json.loads(run([vercel, "inspect", "https://sak-os.vercel.app", "--json"]))
            run([vercel, "redeploy", deployment["id"]])
        print(f"Vercel: {len(vercel_changed)} variable(s) updated; " +
              ("redeployed" if vercel_changed else "already current"))


def sync(*, write: bool) -> None:
    targets = plan(read_source())
    for service, entries in targets.items():
        print(f"{service.title()}: {', '.join(sorted(entries)) or 'no configured values'}")
    if not write:
        print("Preview only. Run npm run env:sync -- --apply to synchronise.")
        return
    destinations = preflight(targets)
    apply(targets, destinations)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync the ignored project .env to SAK OS services")
    parser.add_argument("--apply", action="store_true", help="update hosted services")
    parser.add_argument("--watch", action="store_true", help="apply after each saved .env change")
    args = parser.parse_args()
    try:
        if args.watch:
            if not args.apply:
                parser.error("--watch also needs --apply")
            last = None
            while True:
                state = SOURCE.stat().st_mtime_ns
                if state != last:
                    time.sleep(1)
                    try:
                        sync(write=True)
                    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as exc:
                        print(f"Environment sync stopped for this edit: {exc}", file=sys.stderr)
                    last = SOURCE.stat().st_mtime_ns
                time.sleep(2)
        else:
            sync(write=args.apply)
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"Environment sync stopped: {exc}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
