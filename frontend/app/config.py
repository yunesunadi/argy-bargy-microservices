from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_FRONTEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
  model_config = SettingsConfigDict(
    env_file=str(_FRONTEND_ROOT / ".env"),
    env_file_encoding="utf-8",
    extra="ignore",
  )

  question_service_base_url: str = "http://127.0.0.1:8000"
  user_service_base_url: str = "http://127.0.0.1:8001"
  answer_service_base_url: str = "http://127.0.0.1:8002"
  interaction_service_base_url: str = "http://127.0.0.1:8003"
  jwt_public_key: str
  display_timezone: str = "Asia/Bangkok"


settings = Settings()
