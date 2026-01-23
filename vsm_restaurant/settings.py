from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    db_url: str = Field(alias="sqlalchemy.url")
    model_config = SettingsConfigDict(env_file="config.env", populate_by_name=True)
