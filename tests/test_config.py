"""
Automated Gate Test: Configuration Validation & Environment Separation (P00-A02)
Validates that configuration fails clearly for missing secrets and strictly separates staging/production.
"""

import pytest
from apps.api.core.config import EnvironmentMode, Settings, load_settings


def test_config_fails_when_secret_key_missing():
    """Verify load_settings fails with a clear message when SECRET_KEY is missing."""
    invalid_env = {
        "ENVIRONMENT": "staging",
        "MCP_AUTH_TOKEN": "valid_token_12345",
    }
    with pytest.raises(ValueError, match="SECRET_KEY is not set"):
        load_settings(env_override=invalid_env)


def test_config_fails_when_mcp_token_missing():
    """Verify load_settings fails with a clear message when MCP_AUTH_TOKEN is missing."""
    invalid_env = {
        "ENVIRONMENT": "staging",
        "SECRET_KEY": "valid_secret_key_12345",
    }
    with pytest.raises(ValueError, match="MCP_AUTH_TOKEN is not set"):
        load_settings(env_override=invalid_env)


def test_config_fails_on_invalid_environment_mode():
    """Verify load_settings rejects unknown environment values."""
    invalid_env = {
        "ENVIRONMENT": "unknown_env",
        "SECRET_KEY": "valid_secret_key_12345",
        "MCP_AUTH_TOKEN": "valid_token_12345",
    }
    with pytest.raises(ValueError, match="Invalid ENVIRONMENT"):
        load_settings(env_override=invalid_env)


def test_production_rejects_short_secret_key():
    """Verify production mode rejects SECRET_KEY shorter than 32 characters."""
    prod_env = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "short_secret_key",
        "MCP_AUTH_TOKEN": "real_secure_token_abcdef1234567890",
        "DATABASE_URL": "postgresql+asyncpg://user:pass@db:5432/counsel_standard_prod",
    }
    with pytest.raises(ValueError, match="at least 32 characters"):
        load_settings(env_override=prod_env)


def test_production_rejects_placeholder_secrets():
    """Verify production mode rejects default/placeholder tokens."""
    prod_env = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "change-me-to-a-secure-random-secret-key-prod",
        "MCP_AUTH_TOKEN": "real_secure_token_abcdef1234567890",
        "DATABASE_URL": "postgresql+asyncpg://user:pass@db:5432/counsel_standard_prod",
    }
    with pytest.raises(ValueError, match="Insecure placeholder detected"):
        load_settings(env_override=prod_env)


def test_production_rejects_sqlite_database():
    """Verify production mode strictly forbids SQLite databases."""
    prod_env = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "a" * 32,
        "MCP_AUTH_TOKEN": "b" * 32,
        "DATABASE_URL": "sqlite+aiosqlite:///./counsel_standard.db",
    }
    with pytest.raises(ValueError, match="SQLite database is not permitted in production"):
        load_settings(env_override=prod_env)


def test_valid_staging_configuration():
    """Verify valid staging configuration loads cleanly."""
    staging_env = {
        "ENVIRONMENT": "staging",
        "SECRET_KEY": "counsel_staging_secret_key_987654321",
        "MCP_AUTH_TOKEN": "counsel_staging_mcp_token_123456789",
        "DATABASE_URL": "sqlite+aiosqlite:///./test.db",
    }
    settings = load_settings(env_override=staging_env)
    assert settings.environment == EnvironmentMode.STAGING
    assert settings.secret_key == "counsel_staging_secret_key_987654321"
    assert settings.mcp_auth_token == "counsel_staging_mcp_token_123456789"
