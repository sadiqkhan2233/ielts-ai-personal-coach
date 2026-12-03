"""Phase 16: speaking fluency metrics and pronunciation practice support."""
import re
from collections import Counter
from datetime import datetime, timezone

import streamlit as st
from groq import Groq

from src.speech import transcribe_audio


FILLER_WORDS = {"um", "uh", "erm", " er", "like", "basically", "actually", "youknow"}
STOPWORDS = {"the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "for", "is", "are", "was", "were", "i", "you", "it", "that", "this", "with", "as", "at", "be", "have", "has", "had", "my", "we", "they", "he", "she"}


def build_fluency_metrics(transcript: str, duration_seconds: int | float | None = None) -> dict:
    """Calculate transparent transcript metrics; never infer pronunciation quality."""
    text = str(transcript or "").strip()
    words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", text.lower())
    if not words:
        raise ValueError("A non-empty transcript is required.")
    counts = Counter(words)
    fillers = sum(counts[word] for word in ("um", "uh", "erm", "like", "basically", "actually"))
    repeated = sum(max(0, count - 1) for word, count in counts.items() if word not in STOPWORDS and count > 1)
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    result = {
        "word_count": len(words),
        "sentence_count": len(sentences),
        "filler_word_count": fillers,
        "repeated_content_word_count": repeated,
        "average_words_per_sentence": round(len(words) / max(1, len(sentences)), 1),
        "duration_seconds": None,
        "words_per_minute": None,
        "pronunciation_assessed": False,
        "measurement_note": "Transcript-based indicators only; they do not measure pauses, hesitation timing, intonation or pronunciation accuracy.",
    }
    if duration_seconds is not None:
        duration = int(duration_seconds)
        if not 1 <= duration <= 900:
            raise ValueError("Speaking duration must be between 1 and 900 seconds.")
        result["duration_seconds"] = duration
        result["words_per_minute"] = round(len(words) * 60 / duration, 1)
    return result


def generate_pronunciation_drills(api_key: str, model: str, transcript: str) -> dict:
    """Suggest practice targets from vocabulary; do not claim to detect mispronunciation."""
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    client = Groq(api_key=api_key, timeout=90.0, max_retries=1)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are an IELTS pronunciation practice tutor. You cannot hear the learner's audio and must never claim that a word was mispronounced. Suggest useful pronunciation practice targets drawn from the transcript. Return valid JSON only."},
            {"role": "user", "content": f"""From this learner transcript, choose up to five useful academic or potentially challenging words to practise. For each provide the word, a simple syllable/stress guide, and a short practice sentence. Do not infer errors or accent quality. Return JSON: {{"targets":[{{"word":"...","stress_guide":"...","practice_sentence":"..."}}]}}. Transcript: {transcript[:5000]}"""},
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=900,
        reasoning_effort="low",
    )
    import json
    try:
        data = json.loads(response.choices[0].message.content or "")
    except (TypeError, ValueError) as exc:
        raise ValueError("Pronunciation practice suggestions were not valid JSON.") from exc
    targets = data.get("targets")
    if not isinstance(targets, list):
        raise ValueError("Pronunciation practice suggestions were incomplete.")
    clean = []
    for item in targets[:5]:
        if isinstance(item, dict) and all(str(item.get(k, "")).strip() for k in ("word", "stress_guide", "practice_sentence")):
            clean.append({k: str(item[k]).strip()[:300] for k in ("word", "stress_guide", "practice_sentence")})
    return {"targets": clean, "disclaimer": "These are practice targets, not detected pronunciation mistakes. The audio is not phonetically scored."}


def render_speaking_fluency_coach(client, user, settings) -> None:
    """Dedicated speaking improvement workflow using existing private session storage."""
    st.divider()
    st.header("🗣️ Speaking Fluency & Pronunciation Coach")
    st.write("Record a response, review transcript-based fluency indicators, and practise selected word stress and pronunciation. Your recordings are transcribed; pronunciation is not automatically scored.")
    prompts = {
        1: "Do you work or are you a student?",
        2: "Describe a skill you would like to learn. Explain why you want to learn it and how it may help you.",
        3: "Should universities focus more on practical skills or theoretical knowledge? Why?",
    }
    part = st.selectbox("Speaking part", [1, 2, 3], format_func=lambda n: f"Part {n}", key="speaking_part")
    prompt = st.selectbox("Practice prompt", [prompts[part]], key="speaking_prompt")
    duration = st.number_input("Approximate speaking duration (seconds)", min_value=1, max_value=900, value=90, step=5, key="speaking_duration")
    recording = st.audio_input("Record your speaking answer", key="speaking_recording")
    if recording:
        st.audio(recording)
        if st.button("Analyse my speaking", type="primary", key="speaking_analyse"):
            if not settings.groq_ready:
                st.warning("Configure GROQ_API_KEY in Streamlit Cloud secrets first.")
            else:
                try:
                    with st.spinner("Transcribing your answer and preparing fluency feedback..."):
                        transcript = transcribe_audio(settings.groq_api_key, settings.groq_stt_model, recording.getvalue(), "speaking_answer.wav", recording.type or "audio/wav")
                        metrics = build_fluency_metrics(transcript, duration)
                        drills = generate_pronunciation_drills(settings.groq_api_key, settings.groq_model, transcript)
                        feedback = {
                            "transcript": transcript,
                            "fluency_metrics": metrics,
                            "pronunciation_practice": drills,
                            "part": part,
                            "prompt": prompt,
                        }
                        saved = client.table("speaking_sessions").insert({
                            "user_id": str(user.id), "part": part, "prompt": prompt,
                            "transcript": transcript, "feedback": feedback,
                            "audio_metrics": metrics,
                        }).execute()
                        st.session_state["phase16_latest"] = feedback
                        st.session_state["phase16_saved"] = bool(getattr(saved, "data", None))
                except Exception as exc:
                    st.error(f"Speaking analysis failed: {type(exc).__name__}: {exc}")

    latest = st.session_state.get("phase16_latest")
    if latest:
        metrics = latest["fluency_metrics"]
        st.markdown("### Your transcript")
        st.write(latest["transcript"])
        cols = st.columns(4)
        cols[0].metric("Words", metrics["word_count"])
        cols[1].metric("Sentences", metrics["sentence_count"])
        cols[2].metric("Filler words", metrics["filler_word_count"])
        cols[3].metric("Words/minute", metrics["words_per_minute"] if metrics["words_per_minute"] is not None else "—")
        st.caption(metrics["measurement_note"])
        st.markdown("### Pronunciation practice")
        for item in latest["pronunciation_practice"]["targets"]:
            with st.expander(item["word"]):
                st.write(f"**Stress guide:** {item['stress_guide']}")
                st.write(f"**Practice sentence:** {item['practice_sentence']}")
        st.caption(latest["pronunciation_practice"]["disclaimer"])
        if st.session_state.get("phase16_saved"):
            st.success("Your speaking practice session has been saved.")

    st.markdown("### Recent speaking practice")
    try:
        rows = (client.table("speaking_sessions").select("part,prompt,transcript,created_at,audio_metrics")
                .eq("user_id", str(user.id)).order("created_at", desc=True).limit(5).execute()).data or []
        if not rows:
            st.info("Your saved speaking sessions will appear here.")
        for row in rows:
            stamp = str(row.get("created_at") or "")[:16].replace("T", " ")
            metric_data = row.get("audio_metrics") or {}
            with st.expander(f"Part {row.get('part', '?')} · {stamp}"):
                st.write(row.get("prompt", ""))
                st.caption(f"Words: {metric_data.get('word_count', '—')} · Filler words: {metric_data.get('filler_word_count', '—')}")
                st.write((row.get("transcript") or "No transcript saved.")[:1200])
    except Exception as exc:
        st.warning(f"Speaking history could not be loaded: {type(exc).__name__}: {exc}")
