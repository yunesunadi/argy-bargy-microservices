from pydantic_settings import BaseSettings

class Settings(BaseSettings):
  database_hostname: str
  database_port: str
  database_password: str
  database_name: str
  database_username: str
  database_sslmode: str = "require"
  jwt_private_key: str
  access_token_expire_minutes: int

  class Config:
    env_file = ".env"

settings = Settings()
