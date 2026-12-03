from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "InvoiceGuard AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = f"sqlite:///{PROJECT_ROOT / 'storage' / 'invoiceguard.db'}"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    UPLOAD_DIR: str = str(PROJECT_ROOT / "storage" / "uploads")
    REPORT_DIR: str = str(PROJECT_ROOT / "storage" / "reports")

    PRICE_TOLERANCE_PCT: float = 0.005  # 0.5%
    AMOUNT_TOLERANCE_ABS: float = 0.05
    TAX_TOLERANCE_ABS: float = 0.05
    QUANTITY_TOLERANCE_ABS: float = 0.001
    MIN_EXTRACTION_CONFIDENCE: float = 0.72
    MAX_EXTRACTION_RETRIES: int = 1
    MANUAL_VERIFICATION_MINUTES: float = 8.5

    SUPPORTED_CURRENCIES: List[str] = Field(
        default_factory=lambda: ["USD", "INR", "EUR", "GBP", "CAD", "AUD"]
    )

    @property
    def resolved_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("sqlite:///./"):
            rel_path = url.replace("sqlite:///./", "", 1)
            return f"sqlite:///{PROJECT_ROOT / rel_path}"
        return url

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def report_path(self) -> Path:
        p = Path(self.REPORT_DIR)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
