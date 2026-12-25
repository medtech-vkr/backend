from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Medtech API"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = "postgresql+psycopg://medtech:change-me@postgres:5432/medtech"
    jwt_secret: str = "change-me-in-production"
    jwt_ttl_minutes: int = 15
    encryption_key: str = ""
    s3_endpoint_url: str = "https://storage.yandexcloud.net"
    s3_region: str = "ru-central1"
    s3_bucket: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    presign_ttl_seconds: int = 600
    max_upload_bytes: int = 130_000_000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
