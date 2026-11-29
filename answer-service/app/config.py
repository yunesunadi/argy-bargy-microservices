from pydantic_settings import BaseSettings

class Settings(BaseSettings):
  database_hostname: str
  database_port: str
  database_password: str
  database_name: str
  database_username: str
  database_sslmode: str = "require"
  jwt_public_key: str

  user_service_base_url: str = "http://127.0.0.1:8001"
  question_service_base_url: str = "http://127.0.0.1:8000"
  interaction_service_base_url: str = "http://127.0.0.1:8003"

  class Config:
    env_file = ".env"

settings = Settings()
