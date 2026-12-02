from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://food:food@127.0.0.1:5434/food"
    jwt_secret: str = Field(min_length=32)
    token_ttl_hours: int = 12
    cookie_secure: bool = False
    frontend_origin: str = "http://localhost:3000"
    osrm_url: str = "https://router.project-osrm.org"


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
