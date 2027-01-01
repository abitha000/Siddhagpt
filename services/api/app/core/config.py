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
    chat_rate_limit_requests: int = 20
    chat_rate_limit_window_seconds: int = 60

    # 3-Agent Sequential Fallback (Groq -> Cloudflare -> Gemini)
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    cloudflare_account_id: str = ""
    cloudflare_api_key: str = ""
    cloudflare_model: str = "@cf/meta/llama-3.1-8b-instruct"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-latest"

    # Automatic OCR for scanned PDF pages (uses GEMINI_API_KEY when set)
    ocr_gemini_model: str = ""
    ocr_render_scale: float = 2.0
    ocr_timeout_seconds: float = 45.0
    # Stop an OCR batch and return to the dashboard after this many seconds.
    ocr_batch_seconds: float = 35.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
