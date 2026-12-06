"""Phase 20: final deployment-readiness checks.

This module reports configuration state only. It never reads, returns, or logs
credential values and does not claim to verify external provider uptime.
"""
from typing import Any


def build_readiness_report(
    settings: Any,
    profile: dict | None,
    python_version: str,
    crewai_available: bool,
) -> dict:
    """Build a safe readiness summary for the signed-in learner's deployment."""
    version_parts = []
    for part in str(python_version).split(".")[:2]:
        try:
            version_parts.append(int(part))
        except ValueError:
            version_parts = []
            break
    supported_python = bool(
        len(version_parts) == 2
        and (3, 10) <= tuple(version_parts) < (3, 14)
    )

    checks = [
        {
            "name": "Supabase configuration",
            "status": "Ready" if settings.supabase_ready else "Action needed",
            "required": True,
            "detail": (
                "Supabase URL and public client key are configured."
                if settings.supabase_ready
                else "Add SUPABASE_URL and SUPABASE_ANON_KEY in Streamlit secrets."
            ),
        },
        {
            "name": "Groq AI configuration",
            "status": "Ready" if settings.groq_ready else "Action needed",
            "required": True,
            "detail": (
                "Groq API key is configured; this does not test provider availability."
                if settings.groq_ready
                else "Add GROQ_API_KEY in Streamlit secrets to enable AI generation."
            ),
        },
        {
            "name": "Learner profile",
            "status": "Ready" if bool(profile) else "Action needed",
            "required": True,
            "detail": (
                "The signed-in learner profile was loaded."
                if profile
                else "The profile was not returned. Check the Supabase profile row and access policies."
            ),
        },
        {
            "name": "Python runtime",
            "status": "Ready" if supported_python else "Review runtime",
            "required": True,
            "detail": (
                f"Python {python_version} is within the supported 3.10–3.13 range."
                if supported_python
                else f"Python {python_version} is outside the supported 3.10–3.13 range; use Python 3.12 for the recommended deployment."
            ),
        },
        {
            "name": "CrewAI multi-agent support",
            "status": "Ready" if crewai_available else "Optional",
            "required": False,
            "detail": (
                "CrewAI is installed in this runtime."
                if crewai_available
                else "CrewAI is unavailable in this runtime. Core IELTS practice remains available; use Python 3.12 and review dependency installation logs to enable it."
            ),
        },
    ]
    required_ready = all(
        item["status"] == "Ready" for item in checks if item["required"]
    )
    return {
        "status": "Ready for normal use" if required_ready else "Setup needs attention",
        "required_ready": required_ready,
        "checks": checks,
        "security_note": (
            "Credential values are never displayed here. Keep Supabase Row Level Security enabled, "
            "use only the Supabase anon/public key, and store all secrets in Streamlit settings."
        ),
        "scope_note": (
            "This is an in-app configuration check, not a live uptime test, security certification, "
            "or official IELTS assessment."
        ),
    }
