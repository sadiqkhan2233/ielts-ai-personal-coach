# IELTS AI Personal Coach

A personal IELTS Academic preparation platform designed around a 60-minute daily study goal and a target band of 7.0. It is developed directly in GitHub and designed for Streamlit Community Cloud deployment — no local server or ngrok is required.

## Implemented

- Streamlit application foundation and learner dashboard
- Supabase email/password registration and login
- PostgreSQL schema for assessments, plans, exercises, attempts, speaking, writing, scores, vocabulary, errors and mock tests
- Row Level Security policies for learner-owned records
- Groq API connection using `openai/gpt-oss-120b`
- AI-generated daily IELTS lesson, saved once per learner per day
- Grammar and sentence feedback with detected errors saved to the private error notebook
- Listening: built-in AI-generated IELTS-style scripts, automatic MP3 voice generation, five comprehension questions, automatic scoring and saved attempts; no learner audio upload required
- Speaking: Parts 1–3 audio recording, Whisper transcription, transcript-based AI feedback and saved speaking sessions
- Reading: original AI-generated Academic passages, eight comprehension questions, answer explanations, automatic scoring and saved attempts
- Writing: Academic Task 1 reports and Task 2 essays, four-criterion formative feedback, word-count guidance, corrected excerpts, sample improvements and saved submissions
- Uses the existing Supabase schema; no additional SQL migration is required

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
│   ├── learning.py
│   ├── llm.py
│   ├── speech.py
│   ├── academic.py
│   └── ui.py
├── supabase/migrations/001_initial_schema.sql
├── tests/test_config.py
└── tests/test_academic.py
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
2. **Groq foundation:** model configuration and connection test — implemented and tested by the owner.
3. **Learning engine:** adaptive daily lesson generation, grammar feedback and private error notebook — implemented and tested by the owner.
4. **Reading and Writing:** AI-generated Academic passages, objective question scoring, Task 1/Task 2 writing and formative criterion feedback — implemented in Phase 5.
5. **Speaking and Listening:** Speaking audio recording and transcript feedback; built-in generated Listening audio, comprehension questions and scoring.
6. **CrewAI workflows:** diagnostic, lesson planning, skill coaching and adaptive learning agent orchestration.
7. **Portfolio features:** vocabulary, spaced repetition, analytics and mock tests.
8. **Hardening:** automated tests, security review and deployment checks.

AI feedback is unofficial practice guidance. The app does not issue official IELTS scores.
