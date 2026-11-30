"""
Counsel Standard Core Configuration Module
Validates environment variables, enforces secret presence, and separates staging/production modes.
"""

import os
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, model_validator


class EnvironmentMode(str, Enum):
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseModel):
    push_enabled: bool = False
    push_vapid_private_key: str = ""
    push_vapid_public_key: str = ""
    push_vapid_subject: str = ""
    environment: EnvironmentMode = Field(default=EnvironmentMode.STAGING)
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    log_level: str = Field(default="INFO")

    secret_key: str = Field(..., description="Application secret key")
    mcp_auth_token: str = Field(..., description="Authentication token for Remote MCP clients")
    database_url: str = Field(
        default="sqlite+aiosqlite:///./counsel_standard.db",
        description="Database connection URL",
    )
    database_ssl_root_cert: Optional[str] = None
    seed_fixtures: bool = True
    provider_sync_enabled: bool = False
    sharepoint_sync_enabled: bool = False
    sharepoint_whatsapp_sync_enabled: bool = False
    sharepoint_campaign_test_folder_id: str = ""
    sharepoint_campaign_test_parent_id: str = ""
    sharepoint_campaign_test_path: str = ""
    agent_routing_enabled: bool = False
    agent_control_enabled: bool = False
    refusal_inspection_enabled: bool = False
    refusal_campaign_ad_ids: str = ""
    refusal_campaign_ids: str = ""
    meta_marketing_access_token: Optional[str] = None
    refusal_inspection_delay_minutes: int = Field(default=0, ge=0, le=60)
    agent_auto_reply_enabled: bool = False
    agent_auto_reply_start_at: Optional[str] = None
    agent_checkpoint_enabled: bool = False
    ai_model_api_url: Optional[str] = None
    ai_model_api_key: Optional[str] = None
    ai_model_name: Optional[str] = None
    ai_model_reasoning_effort: str = "low"
    ai_model_completion_tokens: int = 4096
    rag_enabled: bool = False
    rag_mock_enabled: bool = False
    embedding_api_url: Optional[str] = None
    embedding_api_key: Optional[str] = None
    embedding_model: str = "text-embedding-3-small"
    rag_min_similarity: float = Field(default=0.35, ge=0, le=1)
    baidu_ocr_enabled: bool = False
    cpu_ocr_enabled: bool = False
    cpu_ocr_languages: str = "eng"
    baidu_ocr_worker_url: Optional[str] = None
    baidu_ocr_worker_token: Optional[str] = None
    baidu_ocr_max_pages: int = Field(default=5, ge=1, le=20)
    meta_app_id: Optional[str] = None
    website_intake_enabled: bool = False
    website_intake_token: Optional[str] = None
    website_greeting_template: str = ""
    website_greeting_language: str = "en_US"
    website_greeting_body: str = ""

    composio_api_key: Optional[str] = None
    composio_asana_auth_config_id: Optional[str] = None
    composio_sharepoint_auth_config_id: Optional[str] = None
    composio_asana_account_id: Optional[str] = None
    composio_sharepoint_account_id: Optional[str] = None
    knowledge_sharepoint_paths: str = "[]"
    composio_webhook_secret: Optional[str] = None
    composio_asana_trigger_slug: Optional[str] = None
    meta_webhook_app_secret: Optional[str] = None
    meta_app_secret: Optional[str] = None
    meta_webhook_verify_token: Optional[str] = None
    meta_workflow_dispatch_token: Optional[str] = None
    meta_outbound_enabled: bool = False
    meta_graph_api_version: Optional[str] = None
    meta_graph_version: str = "v23.0"
    meta_access_token: Optional[str] = None
    meta_media_host_suffixes: str = "lookaside.fbsbx.com,.fbcdn.net"
    whatsapp_public_intake_enabled: bool = False
    whatsapp_pilot_phone_number_id: Optional[str] = None
    whatsapp_pilot_sender_wa_id: Optional[str] = None
    whatsapp_pilot_additional_senders: str = ""

    def whatsapp_recipient_allowed(self, recipient: str) -> bool:
        return (isinstance(recipient, str) and recipient.isascii() and recipient.isdigit()
                and 8 <= len(recipient) <= 15
                and (self.whatsapp_public_intake_enabled or recipient in self.whatsapp_pilot_recipients))

    def whatsapp_record_allowed(self, is_test: bool) -> bool:
        return is_test or self.whatsapp_public_intake_enabled

    @property
    def whatsapp_pilot_recipients(self) -> set[str]:
        return {value.strip() for value in [self.whatsapp_pilot_sender_wa_id or "", *self.whatsapp_pilot_additional_senders.split(",")] if value.strip()}

    asana_intake_project_gid: Optional[str] = None
    asana_webhook_route_token: Optional[str] = None
    asana_form_field_map: Optional[str] = None
    asana_form_section_gid: Optional[str] = None
    asana_form_origin_field_gid: Optional[str] = None
    asana_form_origin_value: Optional[str] = None
    asana_form_origin_signature: Optional[str] = None
    asana_qualification_form_signature: Optional[str] = None
    asana_crm_id_field_gid: Optional[str] = None
    asana_intake_start_at: Optional[str] = None
    asana_reconciliation_seconds: int = Field(default=300, ge=30, le=3600)
    asana_intake_owner_id: Optional[str] = None
    asana_work_enabled: bool = False
    asana_work_auto_enabled: bool = False
    asana_work_assignee_map: str = "{}"
    asana_stage_section_map: str = "{}"
    intake_first_contact_minutes: Optional[int] = None
    sharepoint_site_name: Optional[str] = None
    sharepoint_pilot_parent_path: Optional[str] = None
    sharepoint_pilot_drive_id: Optional[str] = None
    sharepoint_pilot_parent_item_id: Optional[str] = None

    provider_encryption_key: Optional[str] = None
    workspace_worker_enabled: bool = False
    email_api_url: Optional[str] = None
    email_api_key: Optional[str] = None
    email_from: Optional[str] = None
    scanner_url: Optional[str] = None
    operator_api_token: Optional[str] = None
    support_email: str = "support@counselstandard.example"
    legacy_pilot_enabled: bool = False

    @model_validator(mode="after")
    def validate_security_and_environment(self) -> "Settings":
        if any(not value.isascii() or not value.isdigit() or not 8 <= len(value) <= 15
               for value in self.whatsapp_pilot_recipients):
            raise ValueError("Pilot recipients must be country-code phone numbers containing digits only.")

        if self.whatsapp_public_intake_enabled:
            if self.environment != EnvironmentMode.TEST:
                raise ValueError("Public intake requires firm-specific WhatsApp onboarding before hosted activation.")
            if not self.whatsapp_pilot_phone_number_id or not self.whatsapp_pilot_phone_number_id.isdigit():
                raise ValueError("Test intake requires a numeric WhatsApp phone-number ID.")
            if not self.agent_control_enabled:
                raise ValueError("Public intake requires staff conversation controls.")

        if self.push_enabled and not self.push_vapid_subject.startswith(("https://", "mailto:")):
            raise ValueError("PUSH_VAPID_SUBJECT must be an HTTPS URL or mailto address when push is enabled.")

        # 1. Validate SECRET_KEY
        if not self.secret_key or not self.secret_key.strip():
            raise ValueError("SECRET_KEY must not be empty.")

        # 2. Validate MCP_AUTH_TOKEN
        if not self.mcp_auth_token or not self.mcp_auth_token.strip():
            raise ValueError("MCP_AUTH_TOKEN must not be empty.")

        # 3. Production Hardening
        if self.environment == EnvironmentMode.PRODUCTION:
            if len(self.secret_key) < 32:
                raise ValueError("In production, SECRET_KEY must be at least 32 characters long.")
            insecure_markers = ["change-me", "example", "test", "placeholder", "dev"]
            if any(marker in self.secret_key.lower() for marker in insecure_markers):
                raise ValueError(
                    f"Insecure placeholder detected in SECRET_KEY for production mode."
                )
            if any(marker in self.mcp_auth_token.lower() for marker in insecure_markers):
                raise ValueError(
                    f"Insecure placeholder detected in MCP_AUTH_TOKEN for production mode."
                )
            if "sqlite" in self.database_url.lower():
                raise ValueError("SQLite database is not permitted in production mode. Use PostgreSQL.")

        if self.provider_sync_enabled and not all((
            self.composio_api_key, self.composio_asana_account_id,
            self.composio_sharepoint_account_id,
        )):
            raise ValueError("Provider sync requires a Composio project key and both connected-account IDs.")

        if self.agent_auto_reply_start_at:
            stamp = datetime.fromisoformat(self.agent_auto_reply_start_at.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError("Automatic reply activation time must include a timezone")
        if self.rag_enabled and (not self.embedding_api_url or not self.embedding_api_url.startswith("https://") or not self.embedding_api_key):
            raise ValueError("Vector retrieval needs an HTTPS embedding endpoint and credential.")
        if self.refusal_inspection_enabled and not (self.agent_auto_reply_enabled and self.agent_routing_enabled and self.meta_outbound_enabled and (self.cpu_ocr_enabled or self.baidu_ocr_enabled)):
            raise ValueError("Refusal inspections require automatic replies, agent routing, Meta outbound and OCR.")
        if self.agent_auto_reply_enabled and not (self.agent_routing_enabled and self.meta_outbound_enabled):
            raise ValueError("Automatic replies require agent routing and Meta outbound.")

        if self.agent_routing_enabled and not all((self.ai_model_api_url, self.ai_model_api_key, self.ai_model_name)):
            raise ValueError("Agent routing needs an AI model endpoint, key and model name.")

        if self.ai_model_api_url and not self.ai_model_api_url.startswith("https://"):
            raise ValueError("AI_MODEL_API_URL must use HTTPS.")
        if self.ai_model_reasoning_effort not in {"none", "minimal", "low", "medium", "high", "xhigh"}:
            raise ValueError("Invalid AI_MODEL_REASONING_EFFORT")
        if not 512 <= self.ai_model_completion_tokens <= 16384:
            raise ValueError("AI_MODEL_COMPLETION_TOKENS must be between 512 and 16384")

        if self.meta_outbound_enabled and not all((self.meta_graph_api_version, self.meta_access_token,
                                                   self.whatsapp_pilot_phone_number_id, self.whatsapp_pilot_sender_wa_id)):
            raise ValueError("Meta outbound requires a Graph version, token, phone ID and pilot recipient.")
        if self.meta_outbound_enabled and not self.agent_control_enabled:
            raise ValueError("Meta outbound requires the approval control centre.")

        if self.baidu_ocr_enabled and not all((self.baidu_ocr_worker_url,
                                               self.baidu_ocr_worker_token)):
            raise ValueError("Unlimited-OCR requires a worker URL and token.")
        if self.baidu_ocr_worker_url and not self.baidu_ocr_worker_url.startswith("https://"):
            raise ValueError("BAIDU_OCR_WORKER_URL must use HTTPS.")
        if self.cpu_ocr_languages not in {"eng", "urd", "eng+urd"}:
            raise ValueError("CPU_OCR_LANGUAGES must be eng, urd or eng+urd.")
        if (self.agent_routing_enabled or self.baidu_ocr_enabled or self.cpu_ocr_enabled) and not self.agent_control_enabled:
            raise ValueError("Agent routing and OCR intake require the control-centre schema to be enabled.")
        if self.agent_checkpoint_enabled and not self.agent_routing_enabled:
            raise ValueError("Agent checkpoints require agent routing.")
        if self.agent_checkpoint_enabled and self.database_url.lower().startswith("sqlite"):
            raise ValueError("Agent checkpoints require PostgreSQL.")

        return self


def load_settings(env_override: Optional[dict] = None) -> Settings:
    """
    Load and validate settings from environment variables or custom dict.
    Fails fast with clear descriptive error messages if required configuration is missing.
    """
    env = env_override if env_override is not None else os.environ

    raw_env_mode = env.get("ENVIRONMENT", "staging").lower()
    try:
        environment = EnvironmentMode(raw_env_mode)
    except ValueError:
        raise ValueError(
            f"Invalid ENVIRONMENT '{raw_env_mode}'. Allowed values: {[e.value for e in EnvironmentMode]}"
        )

    secret_key = env.get("SECRET_KEY")
    if not secret_key:
        raise ValueError("Missing required configuration: SECRET_KEY is not set.")

    mcp_auth_token = env.get("MCP_AUTH_TOKEN")
    if not mcp_auth_token:
        raise ValueError("Missing required configuration: MCP_AUTH_TOKEN is not set.")

    return Settings(
        environment=environment,
        push_enabled=env.get("PUSH_ENABLED", "false").lower() == "true",
        push_vapid_private_key=env.get("PUSH_VAPID_PRIVATE_KEY", ""),
        push_vapid_public_key=env.get("PUSH_VAPID_PUBLIC_KEY", ""),
        push_vapid_subject=env.get("PUSH_VAPID_SUBJECT", ""),
        host=env.get("HOST", "0.0.0.0"),
        port=int(env.get("PORT", "8000")),
        log_level=env.get("LOG_LEVEL", "INFO"),
        secret_key=secret_key,
        mcp_auth_token=mcp_auth_token,
        database_url=env.get("DATABASE_URL", "sqlite+aiosqlite:///./counsel_standard.db"),
        database_ssl_root_cert=env.get("DATABASE_SSL_ROOT_CERT"),
        seed_fixtures=env.get("SEED_FIXTURES", "true" if environment == EnvironmentMode.TEST else "false").lower() == "true",
        provider_sync_enabled=env.get("PROVIDER_SYNC_ENABLED", "false").lower() == "true",
        website_intake_enabled=env.get("WEBSITE_INTAKE_ENABLED", "false").lower() == "true",
        website_intake_token=env.get("WEBSITE_INTAKE_TOKEN"),
        website_greeting_template=env.get("WEBSITE_GREETING_TEMPLATE", ""),
        website_greeting_language=env.get("WEBSITE_GREETING_LANGUAGE", "en_US"),
        website_greeting_body=env.get("WEBSITE_GREETING_BODY", ""),
        sharepoint_whatsapp_sync_enabled=env.get("SHAREPOINT_WHATSAPP_SYNC_ENABLED", "false").lower() == "true",
        sharepoint_campaign_test_folder_id=env.get("SHAREPOINT_CAMPAIGN_TEST_FOLDER_ID", ""),
        sharepoint_campaign_test_parent_id=env.get("SHAREPOINT_CAMPAIGN_TEST_PARENT_ID", ""),
        sharepoint_campaign_test_path=env.get("SHAREPOINT_CAMPAIGN_TEST_PATH", ""),
        sharepoint_sync_enabled=env.get("SHAREPOINT_SYNC_ENABLED", "false").lower() == "true",
        agent_routing_enabled=env.get("AGENT_ROUTING_ENABLED", "false").lower() == "true",
        agent_auto_reply_start_at=env.get("AGENT_AUTO_REPLY_START_AT"),
        refusal_inspection_enabled=env.get("REFUSAL_INSPECTION_ENABLED", "false").lower() == "true",
        refusal_campaign_ids=env.get("REFUSAL_CAMPAIGN_IDS", ""),
        meta_marketing_access_token=env.get("META_MARKETING_ACCESS_TOKEN"),
        refusal_campaign_ad_ids=env.get("REFUSAL_CAMPAIGN_AD_IDS", ""),
        refusal_inspection_delay_minutes=int(env.get("REFUSAL_INSPECTION_DELAY_MINUTES", "0")),
        agent_auto_reply_enabled=env.get("AGENT_AUTO_REPLY_ENABLED", "false").lower() == "true",
        agent_control_enabled=env.get("AGENT_CONTROL_ENABLED", "false").lower() == "true",
        agent_checkpoint_enabled=env.get("AGENT_CHECKPOINT_ENABLED", "false").lower() == "true",
        ai_model_api_url=env.get("AI_MODEL_API_URL"),
        ai_model_api_key=env.get("AI_MODEL_API_KEY"),
        rag_enabled=env.get("RAG_ENABLED", "false").lower() == "true",
        rag_mock_enabled=env.get("RAG_MOCK_ENABLED", "false").lower() == "true",
        embedding_api_url=env.get("EMBEDDING_API_URL"),
        embedding_api_key=env.get("EMBEDDING_API_KEY") or (env.get("AI_MODEL_API_KEY") if env.get("EMBEDDING_API_URL", "").startswith("https://api.openai.com/") else None),
        embedding_model=env.get("EMBEDDING_MODEL", "text-embedding-3-small"),
        rag_min_similarity=float(env.get("RAG_MIN_SIMILARITY", "0.35")),
        ai_model_name=env.get("AI_MODEL_NAME"),
        ai_model_reasoning_effort=env.get("AI_MODEL_REASONING_EFFORT", "low"),
        ai_model_completion_tokens=int(env.get("AI_MODEL_COMPLETION_TOKENS", "4096")),
        baidu_ocr_enabled=env.get("BAIDU_OCR_ENABLED", "false").lower() == "true",
        cpu_ocr_enabled=env.get("CPU_OCR_ENABLED", "false").lower() == "true",
        cpu_ocr_languages=env.get("CPU_OCR_LANGUAGES", "eng"),
        baidu_ocr_worker_url=env.get("BAIDU_OCR_WORKER_URL"),
        baidu_ocr_worker_token=env.get("BAIDU_OCR_WORKER_TOKEN"),
        baidu_ocr_max_pages=int(env.get("BAIDU_OCR_MAX_PAGES", "5")),
        meta_app_id=env.get("META_APP_ID"),
        composio_api_key=env.get("COMPOSIO_API_KEY"),
        composio_asana_auth_config_id=env.get("COMPOSIO_ASANA_AUTH_CONFIG_ID"),
        composio_sharepoint_auth_config_id=env.get("COMPOSIO_SHAREPOINT_AUTH_CONFIG_ID"),
        composio_asana_account_id=env.get("COMPOSIO_ASANA_ACCOUNT_ID"),
        composio_sharepoint_account_id=env.get("COMPOSIO_SHAREPOINT_ACCOUNT_ID"),
        knowledge_sharepoint_paths=env.get("KNOWLEDGE_SHAREPOINT_PATHS", "[]"),
        composio_webhook_secret=env.get("COMPOSIO_WEBHOOK_SECRET"),
        composio_asana_trigger_slug=env.get("COMPOSIO_ASANA_TRIGGER_SLUG"),
        meta_webhook_app_secret=env.get("META_WEBHOOK_APP_SECRET") or env.get("META_APP_SECRET"),
        meta_app_secret=env.get("META_APP_SECRET") or env.get("META_WEBHOOK_APP_SECRET"),
        meta_webhook_verify_token=env.get("META_WEBHOOK_VERIFY_TOKEN"),
        meta_workflow_dispatch_token=env.get("META_WORKFLOW_DISPATCH_TOKEN"),
        meta_outbound_enabled=env.get("META_OUTBOUND_ENABLED", "false").lower() == "true",
        meta_graph_api_version=env.get("META_GRAPH_API_VERSION"),
        meta_graph_version=env.get("META_GRAPH_VERSION") or env.get("META_GRAPH_API_VERSION") or "v23.0",
        meta_access_token=env.get("META_ACCESS_TOKEN"),
        meta_media_host_suffixes=env.get("META_MEDIA_HOST_SUFFIXES", "lookaside.fbsbx.com,.fbcdn.net"),
        whatsapp_public_intake_enabled=env.get("WHATSAPP_PUBLIC_INTAKE_ENABLED", "false").lower() == "true",
        whatsapp_pilot_phone_number_id=env.get("WHATSAPP_PILOT_PHONE_NUMBER_ID"),
        whatsapp_pilot_sender_wa_id=env.get("WHATSAPP_PILOT_SENDER_WA_ID"),
        whatsapp_pilot_additional_senders=env.get("WHATSAPP_PILOT_ADDITIONAL_SENDERS", ""),
        asana_intake_project_gid=env.get("ASANA_INTAKE_PROJECT_GID"),
        asana_webhook_route_token=env.get("ASANA_WEBHOOK_ROUTE_TOKEN"),
        asana_form_field_map=env.get("ASANA_FORM_FIELD_MAP"),
        asana_form_section_gid=env.get("ASANA_FORM_SECTION_GID"),
        asana_form_origin_field_gid=env.get("ASANA_FORM_ORIGIN_FIELD_GID"),
        asana_form_origin_value=env.get("ASANA_FORM_ORIGIN_VALUE"),
        asana_form_origin_signature=env.get("ASANA_FORM_ORIGIN_SIGNATURE"),
        asana_qualification_form_signature=env.get("ASANA_QUALIFICATION_FORM_SIGNATURE"),
        asana_crm_id_field_gid=env.get("ASANA_CRM_ID_FIELD_GID"),
        asana_intake_start_at=env.get("ASANA_INTAKE_START_AT"),
        asana_reconciliation_seconds=int(env.get("ASANA_RECONCILIATION_SECONDS", "300")),
        asana_intake_owner_id=env.get("ASANA_INTAKE_OWNER_ID"),
        asana_work_enabled=env.get("ASANA_WORK_ENABLED", "false").lower() == "true",
        asana_work_auto_enabled=env.get("ASANA_WORK_AUTO_ENABLED", "false").lower() == "true",
        asana_work_assignee_map=env.get("ASANA_WORK_ASSIGNEE_MAP", "{}"),
        asana_stage_section_map=env.get("ASANA_STAGE_SECTION_MAP", "{}"),
        intake_first_contact_minutes=int(env["INTAKE_FIRST_CONTACT_MINUTES"]) if env.get("INTAKE_FIRST_CONTACT_MINUTES") else None,
        sharepoint_site_name=env.get("SHAREPOINT_SITE_NAME"),
        sharepoint_pilot_parent_path=env.get("SHAREPOINT_PILOT_PARENT_PATH"),
        sharepoint_pilot_drive_id=env.get("SHAREPOINT_PILOT_DRIVE_ID"),
        sharepoint_pilot_parent_item_id=env.get("SHAREPOINT_PILOT_PARENT_ITEM_ID"),
        provider_encryption_key=env.get("PROVIDER_ENCRYPTION_KEY"),
        workspace_worker_enabled=env.get("WORKSPACE_WORKER_ENABLED", "false").lower() == "true",
        email_api_url=env.get("EMAIL_API_URL"),
        email_api_key=env.get("EMAIL_API_KEY"),
        email_from=env.get("EMAIL_FROM"),
        scanner_url=env.get("SCANNER_URL"),
        operator_api_token=env.get("OPERATOR_API_TOKEN"),
        support_email=env.get("SUPPORT_EMAIL") or "support@counselstandard.example",
        legacy_pilot_enabled=env.get("LEGACY_PILOT_ENABLED", "true" if environment == EnvironmentMode.TEST else "false").lower() == "true",
    )
