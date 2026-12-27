from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "twiggy_genie"
    jwt_secret: str = "change-me-in-development-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    cors_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ])
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    llm_provider: str = "mock"
    llm_model: str = "llama-3.3-70b-versatile"
    openrouter_model: str = "openai/gpt-4o-mini"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_runtime_configuration(self) -> "Settings":
        if self.app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production")
        if self.jwt_algorithm not in {"HS256", "HS384", "HS512"}:
            raise ValueError("JWT_ALGORITHM must be a supported HMAC algorithm")
        if self.jwt_expire_minutes < 1:
            raise ValueError("JWT_EXPIRE_MINUTES must be at least 1")
        if self.llm_provider.lower() not in {"mock", "groq", "openrouter"}:
            raise ValueError("LLM_PROVIDER must be mock, groq, or openrouter")
        if any(not origin.strip() for origin in self.cors_origins):
            raise ValueError("CORS_ORIGINS cannot contain empty origins")

        if self.app_env == "production":
            if self.jwt_secret == "change-me-in-development-change-me" or len(self.jwt_secret) < 32:
                raise ValueError(
                    "Production JWT_SECRET must be a unique secret of at least 32 characters"
                )
            if self.mongodb_uri == "mongodb://localhost:27017":
                raise ValueError("Production MONGODB_URI must be configured")
            if not self.cors_origins or "*" in self.cors_origins:
                raise ValueError("Production CORS_ORIGINS must list explicit trusted origins")
            if self.llm_provider.lower() == "groq" and not self.groq_api_key:
                raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")
            if self.llm_provider.lower() == "openrouter" and not self.openrouter_api_key:
                raise ValueError("OPENROUTER_API_KEY is required when LLM_PROVIDER=openrouter")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
