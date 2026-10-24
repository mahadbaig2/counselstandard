"""Read-only launch checks. Never print credentials or change production settings."""
import argparse
import json

import httpx
from dotenv import dotenv_values

from scripts.sync_env import SOURCE, command, run


def configuration_checks(values):
    enabled = lambda key: values.get(key, "false").lower() == "true"
    phone = values.get("WHATSAPP_PILOT_PHONE_NUMBER_ID", "")
    return {
        "real_business_number_configured": bool(phone and phone.isdigit() and phone != "1380844311777429"),
        "public_intake_enabled": enabled("WHATSAPP_PUBLIC_INTAKE_ENABLED"),
        "staff_controls_enabled": enabled("AGENT_CONTROL_ENABLED"),
        "automatic_replies_enabled": enabled("AGENT_AUTO_REPLY_ENABLED") and enabled("META_OUTBOUND_ENABLED"),
        "agents_configured": enabled("AGENT_ROUTING_ENABLED") and all(values.get(k) for k in
            ("AI_MODEL_API_URL", "AI_MODEL_API_KEY", "AI_MODEL_NAME")),
        "approved_knowledge_enabled": enabled("RAG_ENABLED") and not enabled("RAG_MOCK_ENABLED"),
        "campaign_configured": enabled("REFUSAL_INSPECTION_ENABLED") and bool(values.get("REFUSAL_CAMPAIGN_AD_IDS")),
        "immediate_inspection_delivery": values.get("REFUSAL_INSPECTION_DELAY_MINUTES", "0") == "0",
        "ocr_enabled": enabled("CPU_OCR_ENABLED") or enabled("BAIDU_OCR_ENABLED"),
        "asana_work_enabled": enabled("PROVIDER_SYNC_ENABLED") and enabled("ASANA_WORK_AUTO_ENABLED")
            and enabled("ASANA_WORK_ENABLED") and bool(values.get("ASANA_WORK_ASSIGNEE_MAP")),
        "sharepoint_filing_enabled": enabled("SHAREPOINT_WHATSAPP_SYNC_ENABLED") and all(values.get(k) for k in
            ("SHAREPOINT_CAMPAIGN_TEST_FOLDER_ID", "SHAREPOINT_CAMPAIGN_TEST_PARENT_ID", "SHAREPOINT_CAMPAIGN_TEST_PATH")),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--railway", action="store_true", help="Inspect hosted settings instead of local .env")
    args = parser.parse_args()
    values = json.loads(run([command("railway"), "variables", "--json"])) if args.railway else dotenv_values(SOURCE)
    checks = configuration_checks(values)
    checks["meta_token_can_access_number"] = False
    try:
        version, phone = values.get("META_GRAPH_API_VERSION", ""), values.get("WHATSAPP_PILOT_PHONE_NUMBER_ID", "")
        if phone.isdigit() and version.startswith("v") and values.get("META_ACCESS_TOKEN"):
            response = httpx.get(f"https://graph.facebook.com/{version}/{phone}",
                headers={"Authorization": "Bearer " + values["META_ACCESS_TOKEN"]},
                params={"fields": "id"}, timeout=20)
            checks["meta_token_can_access_number"] = response.is_success and response.json().get("id") == phone
    except (httpx.HTTPError, ValueError):
        pass
    print(json.dumps({"configuration_checks": checks,
        "blocking_configuration": [name for name, passed in checks.items() if not passed],
        "manual_acceptance": ["Confirm durable token and real-number Meta setup",
            "Real ad referral through document upload and scheduled PDF delivery",
            "Confirm staff escalation coverage and backup recovery"]}, indent=2))
    return 0 if all(checks.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
