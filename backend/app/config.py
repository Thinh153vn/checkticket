from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./data/flight_hunter.db"
    app_env: str = "development"
    log_level: str = "INFO"
    default_currency: str = "JPY"
    default_scan_interval_minutes: int = 20
    quiet_hours_start: str = "01:00"
    quiet_hours_end: str = "06:00"

    gmail_user: str = ""
    gmail_app_password: str = ""
    gmail_enabled: bool = True

    proxy_url: str = ""
    rapidapi_key: str = ""
    rapidapi_skyscanner_host: str = "skyscanner44.p.rapidapi.com"


settings = Settings()
