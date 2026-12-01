# IELTS AI Personal Coach

A personal IELTS Academic preparation platform designed around a 60-minute daily study goal and a target band of 7.0. It is developed directly in GitHub and designed for Streamlit Community Cloud deployment — no local server or ngrok is required.

## Implemented

- Streamlit application foundation and learner dashboard
- Supabase email/password registration and login
- PostgreSQL schema for assessments, plans, exercises, attempts, speaking, writing, scores, vocabulary, errors and mock tests
- Row Level Security policies for learner-owned records
- Groq API connection test using `openai/gpt-oss-120b`

## Repository structure

```text
.
├── app.py
├── requirements.txt
├── .gitignore
├── .streamlit/config.toml
├── src/
│   ├── __init__.py
│   ├── auth.py
│   ├── config.py
│   ├── database.py
│   ├── llm.py
│   └── ui.py
├── supabase/migrations/001_initial_schema.sql
└── tests/test_config.py
```

## Supabase setup

1. Create a project at https://supabase.com/.
2. Open SQL Editor in your Supabase project.
3. Run all SQL in `supabase/migrations/001_initial_schema.sql`.
4. In Authentication → Providers, enable Email authentication.
5. Choose whether email confirmation is required.
6. Use the project URL and anon/public key in Streamlit secrets. Never put the service_role key in this app or GitHub.

## Streamlit Community Cloud secrets

In Manage app → Settings → Secrets, configure:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_ANON_PUBLIC_KEY"
GROQ_API_KEY = "YOUR_GROQ_API_KEY"
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_STT_MODEL = "whisper-large-v3-turbo"
```

Keep all real credentials in Streamlit secrets only. Never commit API keys to GitHub or share them in chat. Do not use the Supabase service_role key in the app.

## Current roadmap

1. **Foundation:** Supabase, authentication and dashboard — implemented and tested by the owner.
2. **Groq foundation:** model configuration and connection test — implemented; requires the owner's API key test.
3. **Diagnostic and learning:** initial skill assessment, Reading and Writing practice, objective scoring and progress persistence.
4. **Speaking and Listening:** recording, transcription and feedback.
5. **CrewAI workflows:** diagnostic, lesson planning, skill coaching, feedback and adaptive learning agents.
6. **Portfolio features:** vocabulary, error notebook, spaced repetition, analytics and mock tests.
7. **Hardening:** tests, security review and deployment checks.

AI feedback is unofficial practice guidance. The app does not issue official IELTS scores.
