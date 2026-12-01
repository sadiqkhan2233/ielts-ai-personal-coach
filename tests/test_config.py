from src.config import Settings


def test_supabase_ready_requires_both_public_credentials():
    assert Settings("https://example.supabase.co", "anon", None, "model", "stt").supabase_ready
    assert not Settings("https://example.supabase.co", None, None, "model", "stt").supabase_ready
    assert not Settings(None, "anon", None, "model", "stt").supabase_ready


def test_default_learning_goal_is_sixty_minutes():
    settings = Settings(None, None, None, "model", "stt")
    assert settings.daily_goal_minutes == 60
    assert settings.target_band == 7.0
