"""Search-service settings (``PDR_`` prefix, like every PropDocs service)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class SearchSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PDR_", env_file=".env", extra="ignore")

    OPENSEARCH_URL: str = "http://localhost:9200"  # https:// for a managed or secured cluster
    OPENSEARCH_USER: str = ""
    OPENSEARCH_PASSWORD: str = ""
    OPENSEARCH_CA_FILE: str = ""  # a private certificate authority; empty = the system's
    OPENSEARCH_SHARDS: int = 1
    OPENSEARCH_REPLICAS: int = 0  # 1 or more on a cluster with several nodes
    OPENSEARCH_INDEX: str = "pdr-properties"


SEARCH_SETTINGS = SearchSettings()
