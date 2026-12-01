# Security Policy

## Supported deployment

The maintained deployment target is Streamlit Community Cloud using the dependencies and configuration documented in README.md.

## Reporting a vulnerability

Please do not publish API keys, access tokens, passwords, private learner records, or exploitable details in public issues.

Use GitHub's private vulnerability reporting feature for this repository if it is enabled. Otherwise, contact the repository owner privately through GitHub.

## Credential handling

- Store Supabase and Groq credentials only in Streamlit Community Cloud secrets.
- Use the Supabase anon/public key in the client; never place the Supabase service-role key in this application.
- Never commit `.env`, `.streamlit/secrets.toml`, access tokens, or real learner data.
- Rotate any credential that may have been exposed.
- Keep Supabase Row Level Security enabled and review policies before adding tables or changing access.

## Learner data

- Use authenticated Supabase sessions and learner-owned row-level security policies.
- Treat learner-submitted text and generated model output as untrusted content.
- Do not send secrets or other learners' records to AI agents.
- AI feedback is educational guidance, not an official IELTS result.
