"""Audio transcription, generated listening practice and speaking feedback."""
import json
from io import BytesIO

from groq import Groq
from gtts import gTTS


def _client(api_key):
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    return Groq(api_key=api_key, timeout=90.0, max_retries=1)


def _json(content):
    result = json.loads((content or "").strip())
    if not isinstance(result, dict):
        raise ValueError("The AI returned an unexpected response.")
    return result


def _validate_listening_exercise(result):
    script = result.get("script", "")
    questions = result.get("questions")
    if not isinstance(script, str) or not 100 <= len(script.split()) <= 450:
        raise ValueError("The generated listening script was too short or too long. Please generate another.")
    if not isinstance(questions, list) or len(questions) != 5:
        raise ValueError("The AI did not create exactly five listening questions.")
    for item in questions:
        if (not isinstance(item, dict) or not item.get("question")
                or not isinstance(item.get("options"), list)
                or len(item["options"]) != 4
                or item.get("correct_index") not in (0, 1, 2, 3)
                or not item.get("explanation")):
            raise ValueError("The generated listening questions were incomplete.")
    return {
        "title": str(result.get("title") or "IELTS Listening Practice"),
        "section": str(result.get("section") or "Academic listening"),
        "script": script,
        "questions": questions,
    }


def generate_listening_exercise(api_key, model, difficulty="Intermediate", section="Academic lecture"):
    """Generate an original IELTS-style listening script and five questions."""
    completion = _client(api_key).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are an expert IELTS Academic listening material writer. Create original practice only; never reproduce real IELTS or copyrighted test content. Return valid JSON only. Questions and answer key must be based strictly on the script."},
            {"role": "user", "content": f"""
Create one original IELTS-style listening exercise.
Difficulty: {difficulty}. Listening context: {section}.
Write a natural spoken script of approximately 180–250 words. Use realistic spoken English,
clear speaker turns where suitable, and useful factual details. Do not add stage directions
that would be spoken aloud. Make it suitable for an IELTS Academic learner aiming for Band 7.
Create exactly five four-option multiple-choice questions testing a mix of main idea,
specific details, purpose and inference. Distractors must be plausible but unambiguously wrong.
Return this JSON structure:
{{
 "title":"short exercise title",
 "section":"context label",
 "script":"complete spoken script",
 "questions":[
  {{"question":"...","options":["...","...","...","..."],"correct_index":0,"explanation":"..."}}
 ]
}}
The learner must not see the script or correct answers before submitting.
"""},
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=2600,
        reasoning_effort="low",
    )
    return _validate_listening_exercise(_json(completion.choices[0].message.content))


def synthesize_listening_audio(script, language="en", accent="co.uk"):
    """Convert generated script into an in-memory MP3 using Google TTS."""
    if not script or not script.strip():
        raise ValueError("There is no listening script to convert into audio.")
    audio = BytesIO()
    gTTS(text=script, lang=language, tld=accent, slow=False).write_to_fp(audio)
    audio.seek(0)
    return audio.getvalue()


def transcribe_audio(api_key, model, audio_bytes, filename, mime_type="audio/webm"):
    if not audio_bytes:
        raise ValueError("The audio recording is empty.")
    if len(audio_bytes) > 20 * 1024 * 1024:
        raise ValueError("Please use an audio file smaller than 20 MB.")
    safe_mime = (mime_type or "audio/webm").split(";", 1)[0].strip().lower()
    allowed_mimes = {"audio/webm", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/ogg", "audio/x-m4a"}
    if safe_mime not in allowed_mimes:
        raise ValueError("Unsupported audio format. Please record or upload a supported audio file.")
    response = _client(api_key).audio.transcriptions.create(
        file=(filename or "recording.webm", audio_bytes, safe_mime),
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
