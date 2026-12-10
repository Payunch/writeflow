from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "WriteFlow AI"
    ENVIRONMENT: str = "development"
    API_PREFIX: str = "/api/v1"
    DATABASE_URL: str = "sqlite:///./writeflow.db"
    JWT_SECRET: str = "change-me-in-production-use-32-char-random-string"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # 2-stage grammar/LLM backends (Oracle Cloud Always Free)
    LANGUAGETOOL_URL: str = "https://api.languagetool.org/v2/check"
    COEDIT_URL: str = ""
    OLLAMA_URL: str = "http://127.0.0.1:11434/api/generate"
    OLLAMA_MODEL: str = "gemma3:4b"
    LLM_API_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gemini-2.5-flash"

    MAX_TEXT_LENGTH: int = 5000
    CORS_ORIGINS: list[str] = ["*"]
    FRONTEND_URL: str = "https://writeflow.141.148.222.24.sslip.io"
    RESEND_API_KEY: str = ""
    RESEND_FROM_EMAIL: str = "WriteFlow AI <onboarding@resend.dev>"

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.ENVIRONMENT.lower() == "production":
            if (
                self.JWT_SECRET.startswith(("change-me", "replace-with"))
                or len(self.JWT_SECRET) < 32
            ):
                raise ValueError("Unsafe JWT_SECRET in production")
            if "changeme_strong_pw" in self.DATABASE_URL:
                raise ValueError("Unsafe default database password in production")
        return self

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
