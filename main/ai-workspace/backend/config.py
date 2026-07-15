"""App config from environment."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    api_title: str = "Team Workspace API"
    debug: bool = False
    database_url: str = "sqlite:///./workspace.db"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
