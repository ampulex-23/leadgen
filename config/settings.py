import os
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from pathlib import Path


class DatabaseSettings(BaseSettings):
    url: str = Field(default_factory=lambda: os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/leadgen'))
    echo: bool = Field(default=False)


class RedisSettings(BaseSettings):
    url: str = Field(default_factory=lambda: os.environ.get('REDIS_URL', 'redis://localhost:6379/0'))


class HeadHunterSettings(BaseSettings):
    client_id: Optional[str] = Field(default=None)
    client_secret: Optional[str] = Field(default=None)
    base_url: str = Field(default='https://api.hh.ru')
    rate_limit: int = Field(default=5)  # requests per minute

    class Config:
        env_prefix = 'HH_'


class DaDataSettings(BaseSettings):
    api_key: Optional[str] = Field(default=None)
    secret_key: Optional[str] = Field(default=None)
    base_url: str = Field(default='https://suggestions.dadata.ru/suggestions/api/4_1/rs')

    class Config:
        env_prefix = 'DADATA_'


class TelegramSettings(BaseSettings):
    bot_token: Optional[str] = Field(default=None)
    chat_id: Optional[str] = Field(default=None)
    api_id: Optional[str] = Field(default=None)
    api_hash: Optional[str] = Field(default=None)
    phone: Optional[str] = Field(default=None)

    class Config:
        env_prefix = 'TELEGRAM_'


class VektorSettings(BaseSettings):
    bot_username: str = Field(default='@VEKTOR_MPFey_Robot')
    api_token: Optional[str] = Field(default=None)
    daily_limit: int = Field(default=1000)
    response_timeout: int = Field(default=30)

    class Config:
        env_prefix = 'VEKTOR_'


class DyxlessSettings(BaseSettings):
    api_token: Optional[str] = Field(default=None)

    class Config:
        env_prefix = 'DYXLESS_'


class DeanonSettings(BaseSettings):
    preferred_bot: str = Field(default='dyxless')  # 'dyxless' or 'vektor'

    class Config:
        env_prefix = 'DEANON_'


class RuCaptchaSettings(BaseSettings):
    api_key: Optional[str] = Field(default=None)

    class Config:
        env_prefix = 'RUCAPTCHA_'


class ProxySettings(BaseSettings):
    list_url: Optional[str] = Field(default=None)
    rotation_interval: int = Field(default=300)  # seconds

    class Config:
        env_prefix = 'PROXY_'


class Settings(BaseSettings):
    app_name: str = Field(default='LeadGen System')
    debug: bool = Field(default=False)
    base_dir: Path = Field(default=Path(__file__).parent.parent)
    openai_api_key: Optional[str] = Field(default=None)
    
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    hh: HeadHunterSettings = Field(default_factory=HeadHunterSettings)
    dadata: DaDataSettings = Field(default_factory=DaDataSettings)
    telegram: TelegramSettings = Field(default_factory=TelegramSettings)
    vektor: VektorSettings = Field(default_factory=VektorSettings)
    dyxless: DyxlessSettings = Field(default_factory=DyxlessSettings)
    deanon: DeanonSettings = Field(default_factory=DeanonSettings)
    rucaptcha: RuCaptchaSettings = Field(default_factory=RuCaptchaSettings)
    proxy: ProxySettings = Field(default_factory=ProxySettings)

    class Config:
        env_file = '.env'
        env_file_encoding = 'utf-8'
        extra = 'ignore'


# Load settings - env vars take precedence over .env file
settings = Settings()
