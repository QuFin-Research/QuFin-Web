from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from QUFIN_* environment variables or a local .env.

    Nothing secret has a default: anything sensitive must come from the environment.
    """

    model_config = SettingsConfigDict(env_prefix="QUFIN_", env_file=".env", extra="ignore")

    environment: Literal["development", "staging", "production"] = "development"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    database_url: str = "sqlite:///./qufin.db"
    # Apply Alembic migrations on startup. Deployments run them as a separate step instead.
    auto_migrate: bool = True

    # FRED/ALFRED (St. Louis Fed). Free key: https://fred.stlouisfed.org/docs/api/api_key.html
    fred_api_key: SecretStr | None = None
    # BLS (Bureau of Labor Statistics). Free key: https://data.bls.gov/registrationEngine/
    bls_api_key: SecretStr | None = None
    eia_api_key: SecretStr | None = None
    # BEA (Bureau of Economic Analysis). Free key: https://apps.bea.gov/API/signup/
    bea_api_key: SecretStr | None = None
    # e-Stat (Japan). Free application ID: https://www.e-stat.go.jp/en/mypage/view/api
    japan_e_stat_api_key: SecretStr | None = None
    # Census Bureau. Free key: https://api.census.gov/data/key_signup.html
    census_api_key: SecretStr | None = None
    # World Trade Organization. Free key: https://apiportal.wto.org/products
    wto_api_key: SecretStr | None = None
    # Bank of Mexico. Free token: https://www.banxico.org.mx/SieAPIRest/service/v1/token?locale=en
    banco_de_mexico_api_key: SecretStr | None = None
    # INEGI (Mexico). Free token: https://www.inegi.org.mx/servicios/api_indicadores.html
    inegi_api_key: SecretStr | None = None
    eia_base_url: str = "https://api.eia.gov/v2"
    fred_base_url: str = "https://api.stlouisfed.org/fred"
    # Raw zone: every fetched payload kept as received. Unset disables it (tests).
    raw_dir: Path | None = None
    # When each supplier was last asked, kept between runs for suppliers that cap requests per
    # hour (rule 28). Unset disables the budget (tests).
    request_ledger_path: Path | None = Path("request_ledger.json")
    # The daily backup: a copy here, and a second one in a folder on another machine or in the
    # cloud when one is named (a copy on the same disk is lost with the disk).
    backup_local_dir: Path = Path("backups")
    backup_dir: Path | None = None

    # Sign-in sessions: an opaque token in an httpOnly cookie, stored server-side as a hash.
    session_cookie_name: str = "qufin_session"
    session_ttl_hours: int = Field(default=168, ge=1, le=720)
    # Must be true whenever the API is served over HTTPS (enforced in production).
    cookie_secure: bool = False
    # Set to the parent domain (e.g. "qufin.ai") when the web app and API are on subdomains.
    cookie_domain: str | None = None
    # Sign-in and sign-up attempts allowed per client IP and email in each window.
    # QuFin decides whether users may see how the scorecard is built (rule 20). "hide" keeps the
    # recipe private (the default); "show" discloses weights and method. Data origin, freshness,
    # confidence and pending releases are always shown either way.
    scorecard_mechanism: Literal["show", "hide"] = "hide"
    # Who may open the admin views and, for admins, start a data refresh. Comma-separated emails;
    # roles are decided here, never by the sign-up form. Empty means nobody (the safe default).
    admin_emails: Annotated[list[str], NoDecode] = []
    data_scientist_emails: Annotated[list[str], NoDecode] = []
    # A manual refresh starts at most this often, and a run older than the timeout is treated
    # as interrupted. Each step (one source) is stopped after the step timeout.
    refresh_min_interval_seconds: int = Field(default=600, ge=0)
    refresh_run_timeout_seconds: int = Field(default=14400, ge=60)  # holds rule 35's ladder
    refresh_step_timeout_seconds: int = Field(default=1800, ge=60)
    auth_rate_limit: int = Field(default=10, ge=1)
    auth_rate_window_seconds: int = Field(default=900, ge=1)

    @field_validator(
        "fred_api_key",
        "bls_api_key",
        "eia_api_key",
        "bea_api_key",
        "census_api_key",
        "japan_e_stat_api_key",
        "wto_api_key",
        "banco_de_mexico_api_key",
        "inegi_api_key",
        mode="before",
    )
    @classmethod
    def blank_key_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("backup_dir", mode="before")
    @classmethod
    def blank_folder_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("admin_emails", "data_scientist_emails", mode="before")
    @classmethod
    def split_emails(cls, value: object) -> object:
        if isinstance(value, str):
            return [e.strip().lower() for e in value.split(",") if e.strip()]
        if isinstance(value, list):
            return [str(e).strip().lower() for e in value if str(e).strip()]
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("CORS origins must be listed explicitly; '*' is not allowed")
        return value

    @model_validator(mode="after")
    def secure_cookies_in_production(self) -> Self:
        if self.environment == "production" and not self.cookie_secure:
            raise ValueError("QUFIN_COOKIE_SECURE must be true in production")
        return self

    @property
    def docs_enabled(self) -> bool:
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
