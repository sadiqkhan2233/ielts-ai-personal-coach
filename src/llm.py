"""Groq LLM client and safe connection-test helper."""
from groq import Groq


def test_groq_connection(api_key: str, model: str) -> str:
    """Send a small IELTS-related prompt and return the model's reply."""
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it in Streamlit Cloud secrets.")

    client = Groq(api_key=api_key)
    completion = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an IELTS Academic English tutor. Reply clearly and briefly. "
                    "Do not claim to be an official IELTS examiner."
                ),
            },
            {
                "role": "user",
                "content": "Give one useful Band 7-level alternative to 'very important' and one example sentence.",
            },
        ],
        max_completion_tokens=400,
    )
    answer = completion.choices[0].message.content
    if not answer:
        raise RuntimeError("Groq returned an empty response. Please try again.")
    return answer.strip()
