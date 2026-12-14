"""Settings from environment variables (prefix CD_). Secrets live in .env locally and in Coolify when deployed."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CD_", env_file=".env", extra="ignore")

    api_token: SecretStr
    search_endpoint: str
    search_key: SecretStr
    search_index: str = "policies"
    docintel_endpoint: str
    docintel_key: SecretStr
    openai_endpoint: str
    openai_key: SecretStr
    openai_api_version: str = "2024-10-21"
    chat_deployment: str
    embed_deployment: str
    embed_dims: int = 1536
    min_score: float = 0.0  # raise once the golden set shows where irrelevant hits start
