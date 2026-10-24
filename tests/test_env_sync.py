"""The one-file env source cannot silently switch live providers or projects."""

import pytest

from scripts.sync_env import modal_worker_deployed, plan


def test_ocr_token_is_one_source_for_railway_and_modal():
    result = plan({"BAIDU_OCR_WORKER_TOKEN": "synthetic-long-random-value"})
    assert result["railway"]["BAIDU_OCR_WORKER_TOKEN"] == "synthetic-long-random-value"
    assert result["modal"]["OCR_WORKER_TOKEN"] == "synthetic-long-random-value"
    assert "OCR_WORKER_TOKEN" not in result["vercel"]


def test_openai_key_alias_only_goes_to_railway():
    result = plan({"OPENAI_API_KEY": "synthetic-project-key"})
    assert result["railway"]["AI_MODEL_API_KEY"] == "synthetic-project-key"
    assert result["modal"] == {} and result["vercel"] == {}


def test_meta_credentials_stay_off_vercel_before_publication():
    result = plan({"META_APP_ID": "1626907418837244",
                   "META_WEBHOOK_APP_SECRET": "synthetic-secret",
                   "META_WEBHOOK_VERIFY_TOKEN": "synthetic-token"})
    assert "META_WEBHOOK_APP_SECRET" in result["railway"]
    assert result["vercel"] == {}


@pytest.mark.parametrize("values", [
    {"ASANA_INTAKE_PROJECT_GID": "another-project"},
    {"SHAREPOINT_SYNC_ENABLED": "true"},
    {"META_VERCEL_WEBHOOK_ENABLED": "true"},
    {"META_OUTBOUND_ENABLED": "true"},
    {"BAIDU_OCR_ENABLED": "true"},
    {"CPU_OCR_ENABLED": "true"},
    {"AGENT_ROUTING_ENABLED": "true"},
    {"META_ACCESS_TOKEN": "synthetic", "META_APP_ID": "other-app"},
    {"OPENAI_API_KEY": "one", "AI_MODEL_API_KEY": "two"},
])
def test_unsafe_or_incomplete_configuration_fails_before_sync(values):
    with pytest.raises(ValueError):
        plan(values)


def test_vercel_url_must_be_exact_backend_origin():
    with pytest.raises(ValueError):
        plan({"VERCEL_API_BASE_URL": "https://sakos-production.up.railway.app.evil.invalid"})


def test_only_deployed_ocr_app_gets_secret_rollover():
    assert not modal_worker_deployed([{"description": "sak-os-ocr", "state": "stopped"}])
    assert not modal_worker_deployed([{"description": "another-app", "state": "deployed"}])
    assert modal_worker_deployed([{"description": "sak-os-ocr", "state": "deployed"}])


def test_hosted_checkpoints_do_not_require_local_postgres():
    result = plan({"AGENT_CHECKPOINT_ENABLED": "false", "RAILWAY_AGENT_CHECKPOINT_ENABLED": "true"})
    assert result["railway"]["AGENT_CHECKPOINT_ENABLED"] == "true"


def test_outbound_can_only_enable_for_authorised_pilot_recipient():
    values = {"META_OUTBOUND_ENABLED": "true", "AGENT_CONTROL_ENABLED": "true",
              "META_APP_ID": "1626907418837244", "META_ACCESS_TOKEN": "synthetic-token",
              "META_GRAPH_API_VERSION": "v26.0", "WHATSAPP_PILOT_PHONE_NUMBER_ID": "1380844311777429",
              "WHATSAPP_PILOT_SENDER_WA_ID": "923181212059"}
    assert plan(values)["railway"]["META_OUTBOUND_ENABLED"] == "true"
    with pytest.raises(ValueError):
        plan({**values, "WHATSAPP_PILOT_SENDER_WA_ID": "923000000000"})


def test_additional_recipient_sync_is_limited_to_authorised_contact():
    assert plan({"WHATSAPP_PILOT_ADDITIONAL_SENDERS": "923406096993"})["railway"]["WHATSAPP_PILOT_ADDITIONAL_SENDERS"] == "923406096993"
    with pytest.raises(ValueError):
        plan({"WHATSAPP_PILOT_ADDITIONAL_SENDERS": "923000000000"})
