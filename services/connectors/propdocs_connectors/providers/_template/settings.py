"""Settings for running the provider as its own MCP server. Rename the prefix (``TEMPLATE_`` → ``BOX_``)."""

from pydantic_settings import SettingsConfigDict

from propdocs_connectors.providers.base import StandaloneSettings


class TemplateSettings(StandaloneSettings):
    model_config = SettingsConfigDict(env_prefix="TEMPLATE_", env_file=".env", extra="ignore")

    API_KEY: str  # the secret
    LOCATION: str  # whatever identifies the folder / bucket / cabinet

    def provider_config(self) -> tuple[dict, str]:
        return {"location": self.LOCATION}, self.API_KEY
