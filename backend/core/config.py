from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_name: str = "EffluentWatch API"
    api_host: str = "0.0.0.0"
    api_port: int = 5000
    log_level: str = "INFO"
    sim_mode: bool = True
    
    # Simple thresholds that could be overridden via env
    cod_limit: float = 150.0
    bod_limit: float = 50.0
    tss_limit: float = 100.0

    class Config:
        env_file = ".env"

settings = Settings()

def get_settings():
    return settings
