from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

    PROJECT_NAME: str = "ORION"
    VERSION: str = "0.1.0"
    DATABASE_URL: str = "sqlite:///./orion_local.db"

    # Security (32-byte hex string to avoid PyJWT warnings)
    SECRET_KEY: str = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "orion-demo-pass"

    MAX_EXPERIMENT_COST_USD: float = 1.00
    MAX_INVESTIGATION_COST_USD: float = 5.00

settings = Settings()
