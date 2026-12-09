from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    model_path: str = "data/06_models/packages/baseline"
    model_version: str = "baseline"
    persistence_mode: str = "disabled"
    database_url: str = "sqlite:///data/predictions.db"
    api_key: str


def get_settings():
    return Settings()
