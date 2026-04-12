from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from config.system_prompt import HEALTH_AGENT_SYSTEM_PROMPT


@dataclass(frozen=True)
class ModelConfig:
    model_id: str
    api_key: str
    base_url: str
    chat_completions_url: str
    system_prompt: str
    memory_max_chars: int
    memory_min_chars: int


def load_model_config() -> ModelConfig:
    """Load model settings from environment variables."""
    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(env_path, override=True)

    model_id = os.getenv("MODEL_ID", "deepseek-chat")
    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    chat_completions_url = f"{base_url.rstrip('/')}/chat/completions"
    system_prompt = HEALTH_AGENT_SYSTEM_PROMPT

    memory_max_chars = int(os.getenv("MEMORY_MAX_CHARS", "12000"))
    memory_min_chars = int(os.getenv("MEMORY_MIN_CHARS", "400"))

    return ModelConfig(
        model_id=model_id,
        api_key=api_key,
        base_url=base_url,
        chat_completions_url=chat_completions_url,
        system_prompt=system_prompt,
        memory_max_chars=memory_max_chars,
        memory_min_chars=memory_min_chars,
    )
