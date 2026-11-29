import ssl
import certifi
import pytest
from apps.api.db.connection import connection_options


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+asyncpg"])
def test_supabase_session_url_uses_verified_tls(scheme):
    url, options = connection_options(
        f"{scheme}://postgres.project:example@aws-0-region.pooler.supabase.com:5432/postgres?sslmode=require"
    )
    assert url.drivername == "postgresql+asyncpg"
    assert "sslmode" not in url.query
    assert options["connect_args"]["ssl"].verify_mode == ssl.CERT_REQUIRED
    assert options["connect_args"]["ssl"].check_hostname
    assert options["pool_pre_ping"]
    assert any(
        any(name == "commonName" and "Supabase" in value for name, value in group)
        for cert in options["connect_args"]["ssl"].get_ca_certs()
        for group in cert.get("subject", ())
    )


def test_supabase_transaction_pooler_explains_supported_mode():
    with pytest.raises(ValueError, match="session pooler"):
        connection_options("postgresql://postgres.project:example@aws-0-region.pooler.supabase.com:6543/postgres")


@pytest.mark.parametrize("mode", ["disable", "prefer", "allow"])
def test_remote_connections_cannot_disable_tls(mode):
    with pytest.raises(ValueError, match="verified TLS"):
        connection_options(f"postgresql://user:example@db.example.com/db?sslmode={mode}")


def test_local_sqlite_does_not_receive_postgres_pool_options():
    url, options = connection_options("sqlite:///./local.db")
    assert url.drivername == "sqlite+aiosqlite"
    assert "connect_args" not in options
    assert "pool_size" not in options


def test_local_postgres_can_use_plaintext_for_isolated_tests():
    url, options = connection_options("postgresql://test@127.0.0.1/db?sslmode=disable")
    assert "sslmode" not in url.query
    assert options["connect_args"]["ssl"] is False


def test_neon_url_keeps_channel_binding_and_verifies_tls():
    url, options = connection_options(
        "postgresql://owner:example@ep-fictional.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )
    assert url.drivername == "postgresql+psycopg"
    assert url.query["channel_binding"] == "require"
    assert url.query["sslmode"] == "verify-full"
    assert url.query["sslrootcert"] == certifi.where()
    assert options["pool_pre_ping"]
