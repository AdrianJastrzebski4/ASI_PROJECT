from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    model_path: str = "data/06_models/packages/ag_fast"
    persistence_mode: Literal["sql", "disabled"] = "disabled"
    database_url: str = "sqlite:///data/predictions.db"
    api_key: str = Field(min_length=1)


def get_settings():
    return Settings()
