"""Connectors-service settings (``PDR_`` prefix, like every PropDocs service)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class ConnectorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PDR_", env_file=".env", extra="ignore")

    CONNECTOR_ROOT: Path = Path.cwd() / "var" / "shared_drives"  # each top-level folder is one source
    MAX_FETCH_BYTES: int = 64 * 1024 * 1024
    MCP_HOST: str = "127.0.0.1"
    MCP_PORT: int = 8200
    ALLOWED_HOSTS: list[str] = ["localhost:*", "127.0.0.1:*", "connectors:*"]  # DNS-rebinding protection
    # Outbound guard for servers an administrator adds from the console (see egress.py). Public hosts are
    # allowed; a host that resolves to a private or loopback address must be listed here. Link-local and
    # cloud-metadata addresses are always refused.
    EGRESS_PRIVATE_HOSTS: list[str] = ["connectors", "localhost", "127.0.0.1", "host.docker.internal"]
    EGRESS_REQUIRE_HTTPS: bool = False  # set true in production: plain http only for listed private hosts


CONNECTOR_SETTINGS = ConnectorSettings()
