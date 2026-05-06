from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://siem:siem_secret_123@localhost:5432/siem_logs"
    api_key_salt: str = "change_this_salt_in_production"

    class Config:
        env_file = ".env"


settings = Settings()
