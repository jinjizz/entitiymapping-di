"""Search-service settings (``PDR_`` prefix, like every PropDocs service)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class SearchSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PDR_", env_file=".env", extra="ignore")

    OPENSEARCH_URL: str = "http://localhost:9200"
    OPENSEARCH_INDEX: str = "pdr-properties"


SEARCH_SETTINGS = SearchSettings()
