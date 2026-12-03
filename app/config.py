import os
from dataclasses import dataclass


@dataclass
class Settings:
    db_path: str = "schoolbot.db"
    secret_key: str = "dev-secret"
    admin_token: str = "dev-admin"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    embed_model: str = "minishlab/potion-multilingual-128M"
    chunk_size: int = 800
    chunk_overlap: int = 100
    top_k: int = 5
    score_threshold: float = 0.05
    max_upload_bytes: int = 20 * 1024 * 1024


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        db_path=env.get("SCHOOLBOT_DB", "schoolbot.db"),
        secret_key=env.get("SCHOOLBOT_SECRET", "dev-secret"),
        admin_token=env.get("SCHOOLBOT_ADMIN_TOKEN", "dev-admin"),
        llm_base_url=env.get("SCHOOLBOT_LLM_BASE_URL", ""),
        llm_api_key=env.get("SCHOOLBOT_LLM_API_KEY", ""),
        llm_model=env.get("SCHOOLBOT_LLM_MODEL", ""),
        embed_model=env.get("SCHOOLBOT_EMBED_MODEL", "minishlab/potion-multilingual-128M"),
    )
