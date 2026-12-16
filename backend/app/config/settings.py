"""Load typed configuration; OS environment takes precedence over .env."""
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / '.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
    )

    app_name: str = Field(default='Dailybase Learning Platform API', min_length=1)
    app_version: str = Field(default='1.0.0', min_length=1)
    app_env: Literal['development', 'test', 'production'] = 'development'
    http_host: str = Field(default='127.0.0.1', min_length=1)
    http_port: int = Field(default=8000, ge=1, le=65535)

    # PostgreSQL configuration (required env variables fail fast if missing)
    db_host: str = Field(min_length=1)
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_user: str = Field(min_length=1)
    db_password: str = Field(min_length=1, repr=False)
    db_name: str = Field(min_length=1)
    db_max_conns: int = Field(default=10, ge=1, le=200)
    db_connect_attempts: int = Field(default=10, ge=1, le=60)

    # JWT Authentication (secret must come from env / .env, never hardcoded)
    jwt_secret: str = Field(min_length=16, repr=False)
    jwt_ttl: int = Field(default=3600, ge=60, le=86400 * 30)

    def db_dsn(self) -> str:
        """Build PostgreSQL connection URI with URL-escaped credentials."""
        user = quote(self.db_user, safe='')
        password = quote(self.db_password, safe='')
        name = quote(self.db_name, safe='')
        return f'postgresql://{user}:{password}@{self.db_host}:{self.db_port}/{name}?sslmode=disable'
