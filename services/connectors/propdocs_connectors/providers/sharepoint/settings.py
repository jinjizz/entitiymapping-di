"""Settings for the standalone SharePoint MCP server (environment, prefix ``SHAREPOINT_``)."""

from pydantic_settings import SettingsConfigDict

from propdocs_connectors.providers.base import StandaloneSettings


class SharePointSettings(StandaloneSettings):
    model_config = SettingsConfigDict(env_prefix="SHAREPOINT_", env_file=".env", extra="ignore")

    TENANT_ID: str
    CLIENT_ID: str
    CLIENT_SECRET: str
    SITE_URL: str  # https://contoso.sharepoint.com/sites/Leasing
    LIBRARY: str = "Documents"
    FOLDER: str = ""  # optional sub-folder, e.g. Marketing/Brochures

    def provider_config(self) -> tuple[dict, str]:
        config = {"tenant_id": self.TENANT_ID, "client_id": self.CLIENT_ID, "site_url": self.SITE_URL,
                  "library": self.LIBRARY, "folder": self.FOLDER}
        return config, self.CLIENT_SECRET
