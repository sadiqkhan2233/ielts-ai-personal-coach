"""Audio transcription and IELTS speaking/listening feedback."""
import json
from groq import Groq


def _client(api_key):
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    return Groq(api_key=api_key, timeout=90.0, max_retries=1)


def _json(content):
    result = json.loads((content or "").strip())
    if not isinstance(result, dict):
        raise ValueError("The AI returned an unexpected response.")
    return result


def transcribe_audio(api_key, model, audio_bytes, filename, mime_type="audio/webm"):
    if not audio_bytes:
        raise ValueError("The audio recording is empty.")
    if len(audio_bytes) > 20 * 1024 * 1024:
        raise ValueError("Please use an audio file smaller than 20 MB.")
    response = _client(api_key).audio.transcriptions.create(
        file=(filename or "recording.webm", audio_bytes, mime_type or "application/octet-stream"),
        model=model, response_format="json",
    )
    transcript = getattr(response, "text", "") or ""
    if not transcript.strip():
        raise ValueError("No speech was detected. Please check the audio.")
    return transcript.strip()


def generate_listening_quiz(api_key, model, transcript):
    response = _client(api_key).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "Create fair IELTS listening comprehension practice from the transcript only. Return valid JSON. Do not copy real IELTS questions."},
            {"role": "user", "content": f"""
Create exactly five multiple-choice comprehension questions. Each must have four options.
Return JSON: {{"questions":[{{"question":"...","options":["A","B","C","D"],"correct_index":0,"explanation":"..."}}]}}
Test main idea, details, purpose and inference. Transcript:
{transcript}
"""},
        ],
        response_format={"type": "json_object"}, max_completion_tokens=1800,
        reasoning_effort="low",
    )
    result = _json(response.choices[0].message.content)
    questions = result.get("questions")
    if not isinstance(questions, list) or len(questions) != 5:
        raise ValueError("The AI could not create five listening questions.")
    for item in questions:
        if len(item.get("options", [])) != 4 or item.get("correct_index") not in (0, 1, 2, 3):
            raise ValueError("The listening quiz format was incomplete.")
    return {"questions": questions}


def review_speaking_transcript(api_key, model, prompt, transcript, part):
    response = _client(api_key).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a supportive IELTS speaking tutor. Evaluate only evidence in the prompt and transcript. Do not claim an official band score or assess pronunciation from text. Return valid JSON."},
            {"role": "user", "content": f"""
IELTS Speaking Part {part}. Prompt: {prompt}
Learner transcript: {transcript}
Return JSON with keys: response_relevance, fluency_coherence, lexical_resource,
grammar_range_accuracy, strengths (array), improvements (array), sample_upgrade,
pronunciation_note. Explain that pronunciation cannot be reliably assessed from transcript alone.
Do not give a numeric band estimate.
"""},
        ],
        response_format={"type": "json_object"}, max_completion_tokens=1800,
        reasoning_effort="low",
    )
    result = _json(response.choices[0].message.content)
    required = ("response_relevance", "fluency_coherence", "lexical_resource",
                "grammar_range_accuracy", "strengths", "improvements",
                "sample_upgrade", "pronunciation_note")
    if any(key not in result for key in required):
        raise ValueError("The speaking feedback was incomplete.")
    return result
