from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    db_path: str = "./data/supply_chain.db"
    api_prefix: str = "/api/v2"
    cors_origins: list[str] = ["*"]

    class Config:
        env_file = ".env"


settings = Settings()
