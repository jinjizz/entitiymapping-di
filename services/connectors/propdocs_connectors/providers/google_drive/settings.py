"""Settings for the standalone Google Drive MCP server (environment, prefix ``GDRIVE_``)."""

from pathlib import Path

from pydantic import model_validator
from pydantic_settings import SettingsConfigDict

from propdocs_connectors.providers.base import StandaloneSettings


class GoogleDriveSettings(StandaloneSettings):
    model_config = SettingsConfigDict(env_prefix="GDRIVE_", env_file=".env", extra="ignore")

    FOLDER_ID: str  # last part of the folder's URL
    SERVICE_ACCOUNT_FILE: Path | None = None  # preferred: a mounted key file
    SERVICE_ACCOUNT_JSON: str = ""  # or the key itself

    @model_validator(mode="after")
    def _one_key(self) -> "GoogleDriveSettings":
        if not self.SERVICE_ACCOUNT_FILE and not self.SERVICE_ACCOUNT_JSON:
            raise ValueError("set GDRIVE_SERVICE_ACCOUNT_FILE or GDRIVE_SERVICE_ACCOUNT_JSON")
        return self

    def provider_config(self) -> tuple[dict, str]:
        key = self.SERVICE_ACCOUNT_FILE.read_text(encoding="utf-8") if self.SERVICE_ACCOUNT_FILE \
            else self.SERVICE_ACCOUNT_JSON
        return {"folder_id": self.FOLDER_ID}, key
