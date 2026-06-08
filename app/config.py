from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./restaurant.db"

    # JWT
    SECRET_KEY: str = "change-this-secret-in-production"
    REFRESH_SECRET_KEY: str = "change-this-refresh-secret-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Inventory alert threshold (units)
    LOW_STOCK_THRESHOLD: int = 10

    # CORS – comma-separated list of allowed origins
    ALLOWED_ORIGINS: str

    # Email (Gmail SMTP)
    SENDER_EMAIL: str = ""
    EMAIL_APP_PASSWORD: str = ""

    # Frontend base URL (for email links)
    FRONTEND_URL: str

    # Email verification token expiry (hours)
    EMAIL_VERIFY_EXPIRE_HOURS: int = 24

    # Password reset token expiry (minutes)
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    # ── Google OAuth2 ──────────────────────────────────────────────────────────
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str

    # ── Microsoft OAuth2 ───────────────────────────────────────────────────────
    MICROSOFT_CLIENT_ID: str
    MICROSOFT_CLIENT_SECRET: str
    MICROSOFT_REDIRECT_URI: str
    MICROSOFT_TENANT_ID: str


    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    model_config = {"env_file": ".env"}


settings = Settings()
