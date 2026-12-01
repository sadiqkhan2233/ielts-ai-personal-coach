"""Centralized application configuration."""
from dataclasses import dataclass, field
import os
from typing import Optional
import streamlit as st


def _read_secret(name: str) -> Optional[str]:
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    value = value or os.getenv(name)
    return str(value).strip() if value else None


@dataclass(frozen=True)
class Settings:
    supabase_url: Optional[str]
    supabase_anon_key: Optional[str] = field(repr=False)
    groq_api_key: Optional[str] = field(repr=False)
    groq_model: str
    groq_stt_model: str
    target_band: float = 7.0
    daily_goal_minutes: int = 60

    @property
    def supabase_ready(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)

    @property
    def groq_ready(self) -> bool:
        return bool(self.groq_api_key)


def get_settings() -> Settings:
    return Settings(
        supabase_url=_read_secret("SUPABASE_URL"),
        supabase_anon_key=_read_secret("SUPABASE_ANON_KEY"),
        groq_api_key=_read_secret("GROQ_API_KEY"),
        groq_model=_read_secret("GROQ_MODEL") or "openai/gpt-oss-120b",
        groq_stt_model=_read_secret("GROQ_STT_MODEL") or "whisper-large-v3-turbo",
    )
