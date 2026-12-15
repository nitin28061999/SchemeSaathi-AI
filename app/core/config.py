from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "SchemeSaathi AI"
    environment: str = "local"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    scheme_data_path: str = "app/data/demo_schemes.json"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

settings = Settings()
