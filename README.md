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
- Phase 16: speaking fluency indicators (word count, sentence count, filler/repeated-word counts and optional words-per-minute), transcript-derived pronunciation practice targets, and private recent-session history. Pronunciation is not phonetically assessed or assigned a score.
- Phase 17: advanced Academic Writing improvement plans with focused rewrite exercises, model revisions, self-checklists, recurring feedback themes and saved Task 1/Task 2 progress history. Uses existing learner-owned writing submissions; no database migration or new API secret.
- Phase 18: full-length IELTS Academic practice examination with 40 Listening questions across four parts, 40 Reading questions across three passages, both Writing tasks, Speaking Parts 1–3, persisted section timers and progress, answer explanations, and evidence-based performance trends. Uses existing learner-owned mock-test records; no database migration or new API secret.
- Phase 19: personalised revision queue from due mistakes, academic vocabulary and unfinished mock exams; in-app reminders; seven-day study minutes, active days, Writing/Speaking activity and four-skill practice evidence. Uses existing learner-owned Supabase records; no migration or new API secret.
- Phase 20: final deployment-readiness panel checks required configuration, learner profile and Python runtime without displaying credentials; optional CrewAI status, regression tests and complete roadmap/deployment guidance.
- Reading: original AI-generated Academic passages, eight comprehension questions, answer explanations, automatic scoring and saved attempts
- Writing: Academic Task 1 reports and Task 2 essays, four-criterion formative feedback, word-count guidance, corrected excerpts, sample improvements and saved submissions
- Uses the existing Supabase schema; no additional SQL migration is required
- CrewAI multi-agent studio: diagnostic analyst, learning planner, skill coach, adaptive strategist and progress evaluator
- CrewAI agents receive only bounded summaries of the signed-in learner's own saved records; Supabase credentials and database tools are never exposed to agents
- Multi-agent plans are saved in the existing learner-owned `learning_activities` table
- Vocabulary Builder: AI-generated academic word packs, English definitions, example sentences, Urdu explanations, manual entry and private saved vocabulary
- Spaced repetition: Again/Hard/Good/Easy review buttons schedule the next revision and persist intervals in Supabase
- Learning analytics: saved objective practice scores, four-skill summaries, study minutes, activity completion, recurring language issues, vocabulary revision and mock-test history
- Full Academic mock centre: original generated Listening and Reading sections, essay and speaking prompts, objective scoring, transcript-based Speaking feedback, four-criterion Writing feedback and a saved final report
- Phase 10: evidence-based 30-day four-skill readiness coverage, target-band context, missing-evidence guidance and seven-day learner progress report. It never converts practice percentages into an IELTS band estimate.
- Phase 11: saved full-mock history with expandable four-skill reports, objective Listening/Reading comparisons, Writing/Speaking feedback summaries and unfinished-section progress. Uses existing learner-owned mock records; no migration or new secret.
- Phase 9: optional live countdown timers for Listening, Reading, Writing and Speaking mock sections; timer deadlines persist in the existing mock-test record and expired timed sections cannot be submitted. Timings are scaled practice limits, not official IELTS exam timings.
- Phase 7 uses existing Supabase tables and row-level security; no new SQL migration or API secret is required
- Phase 8: credential-redacted settings, bounded AI inputs, prompt-injection-aware tutor instructions and audio MIME validation
- Automated quality checks: Python compilation, offline tests, Bandit static analysis, pip-audit dependency checks, Gitleaks secret scanning and CodeQL analysis
- Phase 20 readiness panel reports configuration state only; it never reveals secret values or claims to certify external uptime/security.
- Dependabot weekly updates for Python dependencies and GitHub Actions
- Security reporting and credential-handling guidance in SECURITY.md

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
│   ├── agents.py
│   ├── phase7.py
│   ├── phase10.py
│   ├── phase12.py
│   ├── phase13.py
│   ├── phase14.py
│   ├── phase15.py
│   ├── phase16.py
│   ├── phase17.py
│   ├── phase18.py
│   ├── phase19.py
│   ├── phase20.py
│   └── ui.py
├── supabase/migrations/001_initial_schema.sql
├── tests/test_config.py
├── tests/test_academic.py
├── tests/test_agents.py
├── tests/test_phase7.py
└── tests/test_security.py
```

## CrewAI deployment requirement

CrewAI currently requires Python `>=3.10,<3.14`. The dependency is conditional in `requirements.txt`, so deployments using Python 3.14 skip CrewAI rather than breaking the existing IELTS application. To enable the multi-agent studio, open your Streamlit Community Cloud app → **Manage app → Settings**, select **Python 3.12** (or another supported version from 3.10 to 3.13) if the setting is available, save, and redeploy. Confirm the app logs show the CrewAI and LiteLLM dependencies installed. No additional API key is required; the workflow reuses the existing Groq API key and configured model.

## CrewAI workflow

The dashboard's **CrewAI Multi-Agent Learning Studio** runs five agents sequentially:

1. **Diagnostic Analyst** reviews available recent skill results, attempts, writing feedback, speaking feedback and recurring errors.
2. **Learning Planner** prepares 3–6 activities totalling the learner's exact daily goal.
3. **Skill Coach** turns the plan into practical skill guidance and mini-exercises.
4. **Adaptive Strategist** recommends evidence-based changes to future practice difficulty and skill balance.
5. **Progress Evaluator** checks consistency and returns the final structured report.

The application fetches learner records using the signed-in Supabase client and existing row-level security. The agents do not have direct database tools, service-role credentials, or access to other learners' data. Missing records are treated as missing evidence, not as zero scores. Each generated plan is saved as a learner-owned activity in the existing `learning_activities` table. The workflow does not create official IELTS band scores.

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
6. **CrewAI workflows:** five-agent diagnostic, lesson planning, skill coaching, adaptive learning and progress evaluation — implemented in this phase.
7. **Portfolio features:** vocabulary builder, spaced repetition, learning analytics and four-skill mock-test centre — implemented in this phase.
8. **Hardening:** automated tests, security workflows, dependency monitoring, secret scanning and input validation — implemented in Phase 8.
9. **Timed exam mode:** persistent section countdowns and deadline enforcement in the four-skill mock centre — implemented in Phase 9.
10. **Personalisation and readiness:** recent evidence coverage, missing-skill guidance and weekly progress reporting — implemented in Phase 10.
11. **Mock-test reporting:** saved four-skill mock history, section-level results and unfinished-test progress summaries — implemented in Phase 11.
12. **Exam-date study planning:** a saved weekly four-skill practice schedule and preparation milestones based on the learner's planned test date — implemented in Phase 12.
13. **Practice progress tracking:** mark scheduled skill activities complete and track completed tasks, minutes and schedule percentage — implemented in Phase 13.
14. **Mistake review and mastery:** revisit saved language errors and schedule spaced revision based on confidence — implemented in Phase 14.
15. **Adaptive learning and weak-skill recovery:** analyse recent practice evidence and recurring mistakes, then recommend a daily four-skill time split and focused tasks — implemented in this phase.
16. **Speaking fluency and pronunciation practice:** transcript-based fluency indicators and personalised pronunciation practice targets — implemented in Phase 16. Targets are suggestions, not phonetic detection.
17. **Advanced Academic Writing improvement:** targeted rewrite exercises, model revisions, self-checklists and progress history — implemented in Phase 17.
18. **Full IELTS Academic exam simulator:** four full sections, saved progress, section timers and evidence-based reports — implemented in Phase 18.
19. **Personalised revision and study insights:** due mistake and vocabulary reminders, unfinished mock prompts and seven-day learning summaries — implemented in Phase 19.
20. **Final QA and production readiness:** safe configuration checks, runtime guidance, regression tests and updated deployment documentation — implemented in Phase 20.

AI feedback is unofficial practice guidance. The app does not issue official IELTS scores.
