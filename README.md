# IELTS AI Personal Coach

A personal IELTS Academic preparation platform designed around a 60-minute daily study goal and a target band of 7.0. It is developed directly in GitHub and designed for Streamlit Community Cloud deployment — no local server or ngrok is required.

## Phase 1 implementation

- Modular Streamlit entry point and reusable UI components
- Supabase email/password sign-up and sign-in
- Learner dashboard showing target band and daily goal
- PostgreSQL schema for profiles, assessments, plans, exercises, attempts, speaking, writing, scores, vocabulary, errors, mock tests and agent logs
- Row Level Security policies for learner-owned records
- Private speaking-audio storage bucket with per-user path policies
- Centralized Streamlit secrets configuration and initial tests

Later-phase modules are shown as planned, not as completed features. Skill scores remain empty until real assessment data is recorded.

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
│   └── ui.py
├── supabase/migrations/001_initial_schema.sql
└── tests/test_config.py
```

## Supabase setup

1. Create a project at https://supabase.com/.
2. Open SQL Editor in your Supabase project.
3. Run all SQL in `supabase/migrations/001_initial_schema.sql`.
4. In Authentication → Providers, enable Email authentication.
5. Choose whether email confirmation is required. If enabled, confirm your email before signing in.
6. Copy the project URL and anon/public key from Project Settings → API. Never put the service_role key in this app or GitHub.

## Streamlit Community Cloud deployment

Deploy this repository at https://share.streamlit.io/ and select `app.py` as the entry point. In Manage app → Settings → Secrets, add:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_ANON_PUBLIC_KEY"
GROQ_API_KEY = "configure_in_a_later_phase"
GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_STT_MODEL = "whisper-large-v3-turbo"
```

Only the two Supabase values are required for Phase 1. Groq settings are reserved for AI features in later phases. Never commit real credentials to GitHub.

## Roadmap

1. **Phase 1:** Repository foundation, database schema, Supabase integration, authentication and dashboard.
2. **Phase 2:** Diagnostic assessment, Reading and Writing modules, verified exercise bank and objective scoring.
3. **Phase 3:** Speaking and Listening modules, microphone recording, transcription and evaluation.
4. **Phase 4:** Six CrewAI agents and adaptive learning workflows.
5. **Phase 5:** Vocabulary, error notebook, spaced repetition, analytics and mock examinations.
6. **Phase 6:** Security audit, automated testing and deployment hardening.

AI feedback will be labelled as unofficial practice guidance. Practice scores will never be presented as official IELTS results.
