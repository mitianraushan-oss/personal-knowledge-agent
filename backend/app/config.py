import json
from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Personal Knowledge Agent"
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://knowledge:knowledge@localhost:5432/knowledge"
    secret_key: str = "development-only-change-this-secret-key"
    access_token_minutes: int = 60
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "knowledge_chunks"
    embedding_model: str = "bge-large"
    model_provider: str = "deterministic"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-latest"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    claude_cli_path: str = "claude"
    claude_cli_model: str = ""
    claude_cli_timeout_seconds: int = 120
    microsoft_tenant_id: str = ""
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    microsoft_access_token: str = ""
    github_token: str = ""
    gitlab_token: str = ""
    otel_exporter_otlp_endpoint: str = ""
    ocr_language: str = "eng"
    max_upload_bytes: int = 50 * 1024 * 1024
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            if value.strip().startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def validate_production(self):
        if self.app_env == "production":
            if len(self.secret_key) < 32 or self.secret_key.startswith("development-only"):
                raise ValueError("SECRET_KEY must contain at least 32 random characters")
            if not self.database_url.startswith(("postgresql+", "postgres://")):
                raise ValueError("Production requires a PostgreSQL DATABASE_URL")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
