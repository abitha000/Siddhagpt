from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    cors_origins: list[str] = ["http://localhost:3000"]
    model_provider: str = ""
    model_api_key: str = ""
    model_name: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
