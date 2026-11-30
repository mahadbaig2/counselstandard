"""Keep test imports away from a developer's .env and persistent CRM database."""
import os
import tempfile
from pathlib import Path

# The application imports load_dotenv() during startup. Block it in tests so
# local production credentials and feature switches cannot affect test runs.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test_secret_key_minimum_32_characters_long_for_test"
os.environ["MCP_AUTH_TOKEN"] = "counsel_test_mcp_bearer_token_99999"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///" + str(Path(tempfile.mkdtemp(prefix="counsel-tests-")) / "crm.db").replace("\\", "/")
os.environ["SUPABASE_STAFF_MAPPING"] = "{}"
os.environ["SEED_FIXTURES"] = "true"
os.environ["ALLOW_TEST_AUTH"] = "false"
os.environ["LEGACY_PILOT_ENABLED"] = "true"
