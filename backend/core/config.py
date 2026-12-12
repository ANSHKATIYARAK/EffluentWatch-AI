from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.core.limits import CPCB_LIMITS


class Settings(BaseSettings):
    """All settings can be overridden with environment variables prefixed EW_,
    e.g. EW_COD_LIMIT=150 or EW_REPLAY=false, or in a .env file."""

    model_config = SettingsConfigDict(env_prefix="EW_", env_file=".env", extra="ignore")

    app_name: str = "EffluentWatch AI"
    api_host: str = "127.0.0.1"
    api_port: int = 5000
    log_level: str = "INFO"

    # Discharge limits (default: CPCB general standards, inland surface water)
    cod_limit: float = CPCB_LIMITS["cod"]
    bod_limit: float = CPCB_LIMITS["bod"]
    tss_limit: float = CPCB_LIMITS["tss"]
    ph_min: float = CPCB_LIMITS["ph_min"]
    ph_max: float = CPCB_LIMITS["ph_max"]

    # Replay of real held-out plant data (used when no live sensors are connected)
    replay: bool = True
    replay_interval_s: float = 2.0

    # Shared secret for /ingest from field devices. Empty = no auth (local demo only).
    ingest_token: str = ""

    def limits(self) -> dict:
        return {"cod": self.cod_limit, "bod": self.bod_limit, "tss": self.tss_limit,
                "ph_min": self.ph_min, "ph_max": self.ph_max}


@lru_cache
def get_settings() -> Settings:
    return Settings()
