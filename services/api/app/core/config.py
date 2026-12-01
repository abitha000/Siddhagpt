from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    cors_origins: list[str] = ["http://localhost:3000"]
    database_url: str = ""
    admin_api_key: str = ""
    b2_endpoint_url: str = ""
    b2_bucket_name: str = "siddhagpt"
    b2_key_id: str = ""
    b2_application_key: str = ""
    b2_region: str = ""
    model_provider: str = ""
    model_base_url: str = "https://api.openai.com/v1"
    model_api_key: str = ""
    model_name: str = ""
    model_timeout_seconds: float = 60.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
