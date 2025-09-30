from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisSettings(BaseSettings):
    """Redis-specific settings."""

    HOST: str = "redis"
    PORT: int = 6379
    DB: int = 0
    PASSWORD: str | None = None
    TASK_RESULT_TTL: int = 3600


class RabbitMQSettings(BaseSettings):
    """RabbitMQ-specific settings."""

    HOST: str = "rabbitmq"
    PORT: int = 5672
    USER: str = "guest"
    PASSWORD: str = "guest"
    VHOST: str = "/"
    GENERATION_QUEUE: str = "generation_queue"

    CONNECTION_RETRIES: int = 10
    RETRY_DELAY: int = 5


class LLMSettings(BaseSettings):
    """LLM API settings."""

    # API_KEY: str = "some-secret-key"
    # API_BASE_URL: str = "https://api.deepseek.com/v1"
    # MODEL_NAME: str = "deepseek-chat"

    API_BASE_URL: str = "http://host.docker.internal:11434/v1"
    API_KEY: str = "ollama"
    MODEL_NAME: str = "llama3.1:8b"


class Settings(BaseSettings):
    """Application settings."""

    API_PORT: int = 8000
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Search Service"
    DEBUG: bool = False

    redis: RedisSettings = RedisSettings()
    rabbitmq: RabbitMQSettings = RabbitMQSettings()
    llm: LLMSettings = LLMSettings()

    ENVIRONMENT: str = "development"

    API_KEYS: str = "vglebovsecretkey"
    API_KEY_HEADER: str = "X-API-Key"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        case_sensitive=False,
    )

    def dict_config(self) -> dict[str, Any]:
        """Convert settings to dictionary format."""
        return {
            "api": {
                "v1_str": self.API_V1_STR,
                "project_name": self.PROJECT_NAME,
                "debug": self.DEBUG,
            },
            "redis": self.redis.model_dump(),
            "rabbitmq": self.rabbitmq.model_dump(),
            "environment": self.ENVIRONMENT,
            "llm": self.llm.model_dump(),
        }


settings = Settings()
