"""Supabase client creation and learner profile helpers."""
from typing import Any, Optional
import streamlit as st
from supabase import Client, create_client
from src.config import Settings


def get_supabase_client(settings: Settings) -> Optional[Client]:
    if not settings.supabase_ready:
        return None
    client = create_client(settings.supabase_url, settings.supabase_anon_key)
    # Streamlit reruns recreate Python objects; re-apply the signed-in user's JWT
    # so Postgres RLS sees the authenticated user on every rerun.
    session = st.session_state.get("auth_session")
    access_token = getattr(session, "access_token", None) if session else None
    if access_token:
        client.postgrest.auth(access_token)
    return client


def fetch_profile(client: Client, user_id: str) -> Optional[dict[str, Any]]:
    response = (
        client.table("profiles")
        .select("id, display_name, target_band, daily_goal_minutes, created_at")
        .eq("id", user_id)
        .maybe_single()
        .execute()
    )
    return response.data if response and response.data else None


def ensure_profile(client: Client, user: Any) -> Optional[dict[str, Any]]:
    user_id = getattr(user, "id", None)
    if not user_id:
        return None
    profile = fetch_profile(client, user_id)
    if profile:
        return profile
    metadata = getattr(user, "user_metadata", None) or {}
    client.table("profiles").insert({
        "id": user_id,
        "display_name": metadata.get("display_name") or metadata.get("full_name") or "",
    }).execute()
    return fetch_profile(client, user_id)
