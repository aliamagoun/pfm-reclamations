"""Configuration centralisée, lue depuis l'environnement ou le fichier .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from psycopg.conninfo import make_conninfo
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    postgres_user: str = "reclamations"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "reclamations"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432

    llm_provider: Literal["ollama", "openai"] = "ollama"
    llm_model: str = "qwen2.5:7b"
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_api_key: SecretStr = SecretStr("")
    llm_temperature: float = 0.0
    llm_num_ctx: int = 8192
    llm_timeout_s: float = 180
    llm_max_retries: int = 2
    judge_model: str = "llama3"

    embedding_model: str = "intfloat/multilingual-e5-base"

    # API : la clé est obligatoire (au moins 32 caractères), voir .env.example.
    api_key: SecretStr = SecretStr("")
    cors_origins: str = "http://localhost:3000"  # liste séparée par des virgules
    rate_limit_default: str = "120/minute"
    rate_limit_submit: str = "10/minute"
    enable_docs: bool = False
    demo_allow_backdate: bool = True  # autorise created_at dans la soumission (démo)

    @property
    def database_dsn(self) -> str:
        # make_conninfo échappe correctement les caractères spéciaux du mot de passe.
        return make_conninfo(
            user=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            dbname=self.postgres_db,
            host=self.postgres_host,
            port=self.postgres_port,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
