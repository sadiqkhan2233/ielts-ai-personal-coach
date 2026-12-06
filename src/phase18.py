"""Phase 18: full-length IELTS Academic exam simulation and evidence-based reports."""
from datetime import datetime, timedelta, timezone
from typing import Any


SECTIONS = ("listening", "reading", "writing", "speaking")
SECTION_MINUTES = {"listening": 40, "reading": 60, "writing": 60, "speaking": 14}


def _now():
    return datetime.now(timezone.utc)


def _generation_error_message(exc: Exception) -> str:
    """Return concise, safe guidance without exposing provider payloads or generated content."""
    message = str(exc)
    if (getattr(exc, "status_code", None) == 429 or "rate_limit_exceeded" in message
            or "RateLimitError" in type(exc).__name__):
        return "Groq is temporarily rate-limited. Please wait about one minute, then try again."
    if "json_validate_failed" in message or "Failed to generate JSON" in message:
        return ("The AI returned an invalid question format after retrying. "
                "Please try again; no incomplete exam has been saved.")
    return "The exam could not be generated. Please try again in a few minutes."


def _json_completion(api_key: str, model: str, system: str, prompt: str,
                     max_tokens: int = 5000) -> dict:
    import json
    import re
    import time
    from groq import Groq

    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")

    response = None
    rate_attempts = 0
    json_attempts = 0
    active_prompt = prompt
    while rate_attempts < 4 and json_attempts < 3:
        try:
            response = Groq(api_key=api_key, timeout=120.0, max_retries=0).chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system + " Output strictly valid JSON. Quote every string value with double quotes; escape quotation marks and backslashes inside strings. Do not include comments, markdown fences, or trailing commas."},
                    {"role": "user", "content": active_prompt},
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=max_tokens,
                reasoning_effort="low",
            )
            break
        except Exception as exc:
            message = str(exc)
            is_rate_limit = (
                getattr(exc, "status_code", None) == 429
                or "rate_limit_exceeded" in message
                or "RateLimitError" in type(exc).__name__
            )
            is_invalid_json = (
                "json_validate_failed" in message or "Failed to generate JSON" in message
            )
            if is_rate_limit and rate_attempts < 3:
                rate_attempts += 1
                match = re.search(r"try again in ([0-9]+(?:\\.[0-9]+)?)s", message, re.IGNORECASE)
                wait_seconds = float(match.group(1)) + 1.0 if match else min(15.0 * rate_attempts, 60.0)
                time.sleep(min(wait_seconds, 65.0))
                continue
            if is_invalid_json and json_attempts < 2:
                json_attempts += 1
                active_prompt = (
                    prompt
                    + "\n\nSTRICT JSON RETRY: The previous response was rejected as invalid JSON. "
                    "Return one complete JSON object only. Every title, passage, question, option, "
                    "and explanation must be a double-quoted JSON string. Keep all explanation "
                    "text inside its quoted string value. Use numeric correct_index values only. "
                    "Do not omit quotation marks, add comments, or use markdown."
                )
                time.sleep(1.0)
                continue
            raise
    if response is None:
        raise RuntimeError("Groq did not return an exam-generation response.")
    try:
        result = json.loads(response.choices[0].message.content or "")
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("The exam content was not valid JSON after retrying.") from exc
    if not isinstance(result, dict):
        raise ValueError("The exam generator returned an unexpected format.")
    return result

def _validate_questions(items: Any, expected: int, label: str) -> list[dict]:
    if not isinstance(items, list) or len(items) != expected:
        raise ValueError(f"{label} must contain exactly {expected} questions.")
    clean = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"{label} question {index} is incomplete.")
        question = str(item.get("question") or "").strip()
        options = item.get("options")
        answer = item.get("correct_index")
        explanation = str(item.get("explanation") or "").strip()
        if (not question or not isinstance(options, list) or len(options) != 4
                or any(not str(x).strip() for x in options)
                or len({str(x).strip().casefold() for x in options}) != 4
                or type(answer) is not int or answer not in range(4)
                or not explanation):
            raise ValueError(f"{label} question {index} failed validation.")
        clean.append({"question": question[:600], "options": [str(x).strip()[:300] for x in options],
                      "correct_index": answer, "explanation": explanation[:700]})
    return clean


def _generate_listening_part(api_key: str, model: str, part: int) -> dict:
    context = [
        "a social conversation about accommodation and student services",
        "a university discussion between students planning a group project",
        "a conversation about a community or educational programme",
        "an academic lecture on a research or scientific topic",
    ][part - 1]
    result = _json_completion(
        api_key, model,
        "Write original IELTS Academic listening practice. Never reproduce official or copyrighted test content. Questions must be answerable only from the spoken script. Return valid JSON.",
        f"""Create Listening Part {part} for an original full-length practice test.
Context: {context}. Write a natural spoken script of 350-450 words with realistic speaker turns or lecture delivery, useful names/numbers/details and clear progression. Generate exactly 10 four-option multiple-choice questions covering main idea, details, purpose and inference. Distractors must be plausible but unambiguously wrong.
Return JSON with title, script and questions. Each question: question, options (4 distinct strings), correct_index (0-3), explanation. No answer key in the script. Do not add any content outside JSON.""",
        3600,
    )
    script = str(result.get("script") or "").strip()
    if len(script.split()) < 250:
        raise ValueError(f"Listening Part {part} script was incomplete. Please regenerate the exam.")
    return {"title": str(result.get("title") or f"Listening Part {part}"),
            "script": script, "questions": _validate_questions(result.get("questions"), 10, f"Listening Part {part}")}


def _generate_reading_passage(api_key: str, model: str, passage_no: int, count: int) -> dict:
    topics = [
        "urban green spaces and public health",
        "the development of renewable energy storage",
        "the role of museums in preserving scientific knowledge",
    ]
    result = _json_completion(
        api_key, model,
        "You are an IELTS Academic Reading test writer. Create entirely original passage and questions. Never reproduce official IELTS or copyrighted passages. Questions and answer key must be grounded in the passage. Return valid JSON.",
        f"""Create Academic Reading passage {passage_no} of an original full-length IELTS practice test.
Topic: {topics[passage_no - 1]}. Write an informative academic passage of 500-650 words with a title and coherent paragraphs. Create exactly {count} four-option multiple-choice questions. Questions should test main ideas, factual detail, inference, writer purpose and vocabulary in context. Each correct answer must be directly supported by the passage. Return JSON: title, passage, questions; each question has question, options (4 distinct options), correct_index (0-3), explanation. No answer text outside JSON.""",
        4600,
    )
    passage = str(result.get("passage") or "").strip()
    if len(passage.split()) < 350:
        raise ValueError(f"Reading passage {passage_no} was incomplete. Please regenerate the exam.")
    return {"title": str(result.get("title") or f"Reading Passage {passage_no}"),
            "passage": passage,
            "questions": _validate_questions(result.get("questions"), count, f"Reading passage {passage_no}")}


def build_full_ielts_exam(api_key: str, model: str) -> dict:
    """Generate an original full-format practice pack: 40 L, 40 R, both Writing tasks and all Speaking parts."""
    listening = [_generate_listening_part(api_key, model, i) for i in range(1, 5)]
    reading = [_generate_reading_passage(api_key, model, i, n)
               for i, n in enumerate((13, 13, 14), 1)]
    return {
        "title": "IELTS Academic Full-Length Practice Examination",
        "format": "Full-length practice blueprint",
        "listening": listening,
        "reading": reading,
        "writing": {
            "task_1": {
                "prompt": "The table below shows the percentage of commuters using four different forms of transport in a city in 2005 and 2025. Car: 48% and 35%; bus: 25% and 30%; train: 15% and 22%; bicycle: 12% and 13%. Summarise the information by selecting and reporting the main features, and make comparisons where relevant.",
                "recommended_minutes": 20, "minimum_words": 150,
            },
            "task_2": {
                "prompt": "Some people believe that governments should invest more in public transport than in building new roads. To what extent do you agree or disagree? Give reasons for your answer and include relevant examples from your knowledge or experience.",
                "recommended_minutes": 40, "minimum_words": 250,
            },
        },
        "speaking": {
            "part_1": {
                "title": "Introduction and interview",
                "questions": [
                    "Do you work or are you a student?",
                    "What do you enjoy most about your studies?",
                    "How do you usually organise your daily schedule?",
                    "Do you prefer studying alone or with other people? Why?",
                    "What kind of technology do you use for learning?",
                ],
            },
            "part_2": {
                "title": "Individual long turn",
                "prompt": "Describe a goal that you worked hard to achieve. You should say what the goal was, why it was important to you, what steps you took, and explain how you felt when you achieved it.",
                "cues": ["what the goal was", "why it mattered", "steps you took", "how you felt"],
            },
            "part_3": {
                "title": "Discussion",
                "questions": [
                    "Why do some people find it easier to achieve goals than others?",
                    "How can schools help young people develop long-term ambitions?",
                    "Do you think people today are under more pressure to succeed than in the past?",
                    "How should people respond when they fail to achieve an important goal?",
                ],
            },
        },
        "time_limits_minutes": dict(SECTION_MINUTES),
    }


def score_objective_section(question_groups: list[dict], answers: list[str | None]) -> dict:
    """Score an objective section and return answer explanations after submission."""
    questions = []
    for group in question_groups or []:
        questions.extend(group.get("questions") or [])
    if len(answers or []) != len(questions):
        raise ValueError("The answer count does not match the exam questions.")
    correct = sum(
        1 for question, answer in zip(questions, answers)
        if answer is not None and str(answer).strip() == question["options"][question["correct_index"]]
    )
    total = len(questions)
    if not total:
        raise ValueError("There are no questions to score.")
    return {
        "correct": correct, "total": total,
        "percentage": round(correct / total * 100, 1),
        "answers": [
            {"question": q["question"], "selected": a,
             "correct_answer": q["options"][q["correct_index"]],
             "is_correct": a == q["options"][q["correct_index"]],
             "explanation": q["explanation"]}
            for q, a in zip(questions, answers)
        ],
    }


def build_exam_performance_report(results: dict, previous_reports: list[dict] | None = None) -> dict:
    """Summarise full mock evidence; do not convert percentages to IELTS band scores."""
    listening = results.get("listening") or {}
    reading = results.get("reading") or {}
    writing = results.get("writing") or {}
    speaking = results.get("speaking") or {}
    objective = []
    for name, section in (("Listening", listening), ("Reading", reading)):
        if isinstance(section.get("percentage"), (int, float)):
            objective.append((name, float(section["percentage"])))
    average = round(sum(x[1] for x in objective) / len(objective), 1) if objective else None
    strengths = [name for name, score in objective if score >= 70]
    priorities = [name for name, score in objective if score < 70]
    if writing:
        priorities.append("Review Writing Task 1 and Task 2 feedback")
    if speaking:
        priorities.append("Practise Speaking Part 1, Part 2 and Part 3 responses")
    trend = None
    completed = [x for x in (previous_reports or []) if isinstance(x, dict)
                 and isinstance(x.get("objective_average"), (int, float))]
    if completed and average is not None:
        prior = float(completed[0]["objective_average"])
        trend = {"previous_objective_average": prior, "change_percentage_points": round(average - prior, 1)}
    return {
        "objective_average": average,
        "listening": listening,
        "reading": reading,
        "writing_task_1_words": writing.get("task_1", {}).get("word_count"),
        "writing_task_2_words": writing.get("task_2", {}).get("word_count"),
        "speaking_parts_completed": len(speaking.get("parts") or {}),
        "strengths": strengths,
        "priority_actions": priorities,
        "trend": trend,
        "disclaimer": "This report summarises practice performance only. Listening and Reading percentages are not IELTS band scores. Writing and Speaking feedback is AI-generated formative guidance, not an official examiner assessment.",
    }


def create_full_exam_record(client: Any, user_id: str, exam: dict) -> dict:
    response = client.table("mock_tests").insert({
        "user_id": user_id, "test_type": "phase18_full_academic",
        "status": "in_progress", "started_at": _now().isoformat(),
        "results": {"exam": exam, "progress": {}},
    }).execute()
    if not response.data:
        raise RuntimeError("The full-length exam could not be saved.")
    return response.data[0]


def save_full_exam_progress(client: Any, user_id: str, exam_id: str,
                            exam: dict, progress: dict) -> dict:
    response = (client.table("mock_tests").update({
        "results": {"exam": exam, "progress": progress},
    }).eq("id", exam_id).eq("user_id", user_id)
      .eq("test_type", "phase18_full_academic").eq("status", "in_progress").execute())
    if not response.data:
        raise RuntimeError("Your exam progress could not be saved.")
    return response.data[0]


def get_active_full_exam(client: Any, user_id: str) -> dict | None:
    response = (client.table("mock_tests")
                .select("id,status,started_at,results,created_at")
                .eq("user_id", user_id).eq("test_type", "phase18_full_academic")
                .eq("status", "in_progress").order("created_at", desc=True)
                .limit(1).execute())
    return response.data[0] if response.data else None


def get_full_exam_history(client: Any, user_id: str, limit: int = 10) -> list[dict]:
    response = (client.table("mock_tests")
                .select("id,status,started_at,completed_at,results,created_at")
                .eq("user_id", user_id).eq("test_type", "phase18_full_academic")
                .order("created_at", desc=True).limit(limit).execute())
    return response.data or []


def complete_full_exam(client: Any, user_id: str, exam_id: str, report: dict) -> dict:
    raw_results = report.pop("_raw_results", {})
    response = (client.table("mock_tests").update({
        "status": "completed", "completed_at": _now().isoformat(),
        "results": {"report": report, **raw_results},
    }).eq("id", exam_id).eq("user_id", user_id)
      .eq("test_type", "phase18_full_academic").eq("status", "in_progress").execute())
    if not response.data:
        raise RuntimeError("The final exam report could not be saved.")
    return response.data[0]


def can_open_section(section: str, completed_sections) -> bool:
    """Enforce the IELTS exam's Listening → Reading → Writing → Speaking order."""
    prerequisites = {
        "listening": (),
        "reading": ("listening",),
        "writing": ("listening", "reading"),
        "speaking": ("listening", "reading", "writing"),
    }
    if section not in prerequisites:
        raise ValueError("Unknown IELTS exam section.")
    completed = set(completed_sections or [])
    return all(required in completed for required in prerequisites[section])


def _remaining(deadline: str) -> int | None:
    try:
        end = datetime.fromisoformat(str(deadline).replace("Z", "+00:00"))
        return max(0, int((end - _now()).total_seconds()))
    except (TypeError, ValueError):
        return None


def _save_progress(client, uid, exam_id, exam, progress):
    save_full_exam_progress(client, uid, exam_id, exam, progress)


def render_full_exam_simulator(client: Any, user, settings, profile: dict) -> None:
    """Streamlit UI for the full-length four-skill examination."""
    import streamlit as st
    from src.speech import synthesize_listening_audio, transcribe_audio, review_speaking_transcript
    from src.academic import review_academic_writing

    uid = str(user.id)
    st.divider()
    st.header("🎓 Phase 18 — Full-Length IELTS Academic Exam")
    st.write("A full-format practice examination with 40 Listening questions, 40 Reading questions, both Writing tasks, and all three Speaking parts.")
    st.caption("Practice timing: Listening 30 minutes plus 10 minutes for answer transfer; Reading 60 minutes; Writing 60 minutes; Speaking up to 14 minutes.")
    st.warning("This is an original practice simulation, not an official IELTS examination. AI feedback is educational guidance only.")
    history = get_full_exam_history(client, uid, 5)
    completed = [x for x in history if x.get("status") == "completed"]
    if completed:
        last_report = (completed[0].get("results") or {}).get("report") or {}
        cols = st.columns(3)
        cols[0].metric("Completed full exams", len(completed))
        cols[1].metric("Latest objective average",
                       f"{last_report.get('objective_average')}%" if last_report.get("objective_average") is not None else "—")
        trend = last_report.get("trend") or {}
        cols[2].metric("Change vs previous",
                       f"{trend.get('change_percentage_points', 0):+} pp" if trend else "First recorded exam")
    for index, record in enumerate(completed[:3], 1):
        report = (record.get("results") or {}).get("report") or {}
        with st.expander(f"Previous full exam {index} · {record.get('completed_at') or record.get('created_at', '')}"):
            st.write(f"Listening: {((record.get('results') or {}).get('listening') or {}).get('percentage', '—')}%")
            st.write(f"Reading: {((record.get('results') or {}).get('reading') or {}).get('percentage', '—')}%")
            st.write(report.get("disclaimer", ""))
            st.write("**Strengths:** " + (", ".join(report.get("strengths") or []) or "More evidence needed"))
            st.write("**Priority actions:** " + (", ".join(report.get("priority_actions") or []) or "Continue balanced practice"))
            trend = report.get("trend") or {}
            if trend:
                st.caption(f"Objective average changed by {trend.get('change_percentage_points', 0):+} percentage points compared with the previous completed full exam.")

    try:
        active = get_active_full_exam(client, uid)
    except Exception as exc:
        st.error(f"Could not load your full exam: {type(exc).__name__}: {exc}")
        return
    if not active:
        if st.button("Generate a new full-length IELTS exam", type="primary",
                     disabled=not settings.groq_ready, use_container_width=True):
            with st.spinner("Creating four Listening parts and three Academic Reading passages. This may take a few minutes..."):
                try:
                    exam = build_full_ielts_exam(settings.groq_api_key, settings.groq_model)
                    active = create_full_exam_record(client, uid, exam)
                    st.success("Your full-length exam has been generated and saved.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Exam generation failed: {_generation_error_message(exc)}")
        return

    exam_id = active["id"]
    saved = active.get("results") or {}
    exam = saved.get("exam") or {}
    progress = saved.get("progress") or {}
    if not exam.get("listening") or not exam.get("reading"):
        st.error("The saved full exam is incomplete. Please generate a new exam.")
        return

    st.info("Your unfinished exam is saved. You can continue after signing in again. Start each section timer when you are ready.")
    timer_map = dict(progress.get("timers") or {})

    def section_timer(section: str):
        minutes = SECTION_MINUTES[section]
        if section in progress:
            st.success(f"{section.title()} section submitted.")
            return False
        if not can_open_section(section, progress.keys()):
            previous = {"reading": "Listening", "writing": "Reading", "speaking": "Writing"}.get(section, "the previous section")
            st.info(f"Complete {previous} before starting {section.title()}.")
            return True
        timer = timer_map.get(section)
        if not timer:
            if st.button(f"Start {section.title()} timer · {minutes} min", key=f"phase18_timer_{section}_{exam_id}"):
                now = _now()
                timer_map[section] = {"started_at": now.isoformat(),
                                      "deadline": (now + timedelta(minutes=minutes)).isoformat()}
                progress["timers"] = timer_map
                _save_progress(client, uid, exam_id, exam, progress)
                st.rerun()
            st.caption(f"Time allowed: {minutes} minutes")
            return False
        remaining = _remaining(timer.get("deadline"))
        if remaining is None:
            st.warning("Timer data is unavailable. Please contact support before continuing.")
            return False
        st.metric(f"{section.title()} time remaining", f"{remaining // 60:02d}:{remaining % 60:02d}")
        if remaining == 0:
            st.error("Time expired. Submit is locked until you restart this section timer.")
            if st.button(f"Restart {section.title()} timer", key=f"phase18_restart_{section}_{exam_id}"):
                now = _now()
                timer_map[section] = {"started_at": now.isoformat(),
                                      "deadline": (now + timedelta(minutes=minutes)).isoformat()}
                progress["timers"] = timer_map
                _save_progress(client, uid, exam_id, exam, progress)
                st.rerun()
            return True
        return False

    # Listening: four parts, ten questions each.
    st.subheader("Section 1 — Listening (40 questions)")
    st.caption("30 minutes of audio followed by 10 minutes for answer transfer in this paper-style practice timer.")
    listening_expired = section_timer("listening")
    if "listening" not in progress and not listening_expired:
        audio_cache = st.session_state.setdefault(f"phase18_audio_{exam_id}", {})
        for part_no, part in enumerate(exam["listening"], 1):
            st.markdown(f"**Part {part_no}: {part.get('title', '')}**")
            if str(part_no) not in audio_cache:
                try:
                    audio_cache[str(part_no)] = synthesize_listening_audio(part["script"])
                except Exception as exc:
                    st.warning(f"Audio for Part {part_no} is unavailable: {type(exc).__name__}.")
            if audio_cache.get(str(part_no)):
                st.audio(audio_cache[str(part_no)], format="audio/mp3")
        with st.form(f"phase18_listening_{exam_id}"):
            l_answers = []
            for part_no, part in enumerate(exam["listening"], 1):
                st.markdown(f"**Part {part_no} questions**")
                for q_no, question in enumerate(part["questions"], 1):
                    st.markdown(f"{(part_no - 1) * 10 + q_no}. {question['question']}")
                    l_answers.append(st.radio("Choose one", question["options"], index=None,
                        key=f"phase18_l_{exam_id}_{part_no}_{q_no}", label_visibility="collapsed"))
            submit_l = st.form_submit_button("Submit all 40 Listening answers")
        if submit_l:
            try:
                scored = score_objective_section(exam["listening"], l_answers)
                progress["listening"] = scored
                _save_progress(client, uid, exam_id, exam, progress)
                st.success(f"Listening submitted: {scored['correct']}/40 correct ({scored['percentage']}%).")
                st.rerun()
            except Exception as exc:
                st.error(f"Listening submission failed: {type(exc).__name__}: {exc}")
    elif "listening" in progress:
        st.success(f"Listening completed: {progress['listening']['correct']}/40 ({progress['listening']['percentage']}%).")
        with st.expander("Review Listening answers and explanations"):
            for index, item in enumerate(progress["listening"]["answers"], 1):
                st.markdown(f"**{index}. {'Correct' if item['is_correct'] else 'Review this answer'}**")
                st.write(f"Your answer: {item['selected'] or 'Not answered'} · Correct answer: {item['correct_answer']}")
                st.caption(item["explanation"])

    # Reading: three passages, 40 questions.
    st.divider()
    st.subheader("Section 2 — Academic Reading (40 questions)")
    reading_expired = section_timer("reading")
    if "reading" not in progress and not reading_expired:
        with st.form(f"phase18_reading_{exam_id}"):
            r_answers = []
            q_index = 0
            for passage_no, passage in enumerate(exam["reading"], 1):
                st.markdown(f"### Passage {passage_no}: {passage.get('title', '')}")
                st.write(passage.get("passage", ""))
                for question in passage["questions"]:
                    q_index += 1
                    st.markdown(f"**{q_index}. {question['question']}**")
                    r_answers.append(st.radio("Choose one", question["options"], index=None,
                        key=f"phase18_r_{exam_id}_{q_index}", label_visibility="collapsed"))
            submit_r = st.form_submit_button("Submit all 40 Reading answers")
        if submit_r:
            try:
                scored = score_objective_section(exam["reading"], r_answers)
                progress["reading"] = scored
                _save_progress(client, uid, exam_id, exam, progress)
                st.success(f"Reading submitted: {scored['correct']}/40 correct ({scored['percentage']}%).")
                st.rerun()
            except Exception as exc:
                st.error(f"Reading submission failed: {type(exc).__name__}: {exc}")
    elif "reading" in progress:
        st.success(f"Reading completed: {progress['reading']['correct']}/40 ({progress['reading']['percentage']}%).")
        with st.expander("Review Reading answers and explanations"):
            for index, item in enumerate(progress["reading"]["answers"], 1):
                st.markdown(f"**{index}. {'Correct' if item['is_correct'] else 'Review this answer'}**")
                st.write(f"Your answer: {item['selected'] or 'Not answered'} · Correct answer: {item['correct_answer']}")
                st.caption(item["explanation"])

    # Writing: both tasks, single 60-minute section.
    st.divider()
    st.subheader("Section 3 — Academic Writing (60 minutes)")
    writing_expired = section_timer("writing")
    if "writing" not in progress and not writing_expired:
        writing_pack = exam["writing"]
        with st.form(f"phase18_writing_{exam_id}"):
            st.markdown("**Task 1 — 20 minutes, at least 150 words**")
            st.write(writing_pack["task_1"]["prompt"])
            task1_text = st.text_area("Your Task 1 response", height=220, key=f"phase18_w1_{exam_id}")
            st.markdown("**Task 2 — 40 minutes, at least 250 words**")
            st.write(writing_pack["task_2"]["prompt"])
            task2_text = st.text_area("Your Task 2 essay", height=300, key=f"phase18_w2_{exam_id}")
            submit_w = st.form_submit_button("Submit both Writing tasks for review")
        if submit_w:
            if len(task1_text.split()) < 30 or len(task2_text.split()) < 30:
                st.warning("Please write at least 30 words for each task so the tutor can review both responses.")
            elif not settings.groq_ready:
                st.error("Groq is not configured.")
            else:
                try:
                    language = profile.get("preferred_explanation_language") or "English"
                    with st.spinner("Reviewing Task 1 and Task 2 against the four IELTS Writing criteria..."):
                        feedback1 = review_academic_writing(settings.groq_api_key, settings.groq_model,
                            "task_1", writing_pack["task_1"]["prompt"], task1_text, language)
                        feedback2 = review_academic_writing(settings.groq_api_key, settings.groq_model,
                            "task_2", writing_pack["task_2"]["prompt"], task2_text, language)
                    progress["writing"] = {
                        "task_1": {"word_count": len(task1_text.split()), "response_text": task1_text, "feedback": feedback1},
                        "task_2": {"word_count": len(task2_text.split()), "response_text": task2_text, "feedback": feedback2},
                    }
                    _save_progress(client, uid, exam_id, exam, progress)
                    st.success("Both Writing tasks and feedback have been saved.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Writing review failed: {type(exc).__name__}: {exc}")
    elif "writing" in progress:
        st.success("Both Writing tasks have been submitted and reviewed.")
        for task in ("task_1", "task_2"):
            item = progress["writing"].get(task) or {}
            st.markdown(f"**{task.replace('_', ' ').title()} · {item.get('word_count', 0)} words**")
            st.write((item.get("feedback") or {}).get("overall_guidance", ""))

    # Speaking: one response for each of three parts.
    st.divider()
    st.subheader("Section 4 — Speaking (Parts 1, 2 and 3)")
    speaking_expired = section_timer("speaking")
    if "speaking" not in progress and not speaking_expired:
        speaking_pack = exam["speaking"]
        speaking_progress = dict(progress.get("speaking_parts") or {})
        for part_key, part_no in (("part_1", 1), ("part_2", 2), ("part_3", 3)):
            part = speaking_pack[part_key]
            st.markdown(f"### {part['title']}")
            if part_no == 2:
                st.write(part["prompt"])
                st.caption("Use the cue points to organise a longer response.")
                st.write(" · ".join(part["cues"]))
            else:
                for question in part["questions"]:
                    st.write(f"- {question}")
            recording = st.audio_input(f"Record Speaking Part {part_no}", key=f"phase18_s_audio_{exam_id}_{part_no}")
            if recording and st.button(f"Transcribe and review Part {part_no}", key=f"phase18_s_submit_{exam_id}_{part_no}"):
                try:
                    prompt = part.get("prompt") or " ".join(part.get("questions") or [])
                    with st.spinner(f"Reviewing Speaking Part {part_no}..."):
                        transcript = transcribe_audio(settings.groq_api_key, settings.groq_stt_model,
                            recording.getvalue(), f"phase18_speaking_part_{part_no}.wav", recording.type or "audio/wav")
                        feedback = review_speaking_transcript(settings.groq_api_key, settings.groq_model,
                            prompt, transcript, part_no)
                    speaking_progress[str(part_no)] = {"transcript": transcript, "feedback": feedback}
                    progress["speaking_parts"] = speaking_progress
                    _save_progress(client, uid, exam_id, exam, progress)
                    st.success(f"Speaking Part {part_no} saved.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Speaking Part {part_no} review failed: {type(exc).__name__}: {exc}")
        if len(speaking_progress) == 3:
            progress["speaking"] = {"parts": speaking_progress}
            _save_progress(client, uid, exam_id, exam, progress)
            st.success("All three Speaking parts are complete.")
    elif "speaking" in progress:
        st.success("All three Speaking parts have been completed.")
        for part_no, item in progress["speaking"].get("parts", {}).items():
            st.markdown(f"**Speaking Part {part_no}**")
            st.write((item.get("feedback") or {}).get("response_relevance", ""))

    # Final report after every section has been submitted.
    st.divider()
    finished_sections = [name for name in SECTIONS if name in progress]
    st.progress(len(finished_sections) / 4, text=f"{len(finished_sections)}/4 exam sections completed")
    if len(finished_sections) == 4:
        report = build_exam_performance_report(progress, [
            (x.get("results") or {}).get("report") or {}
            for x in completed
        ])
        report["_raw_results"] = {name: progress[name] for name in SECTIONS}
        if st.button("Finish exam and save full performance report", type="primary", key=f"phase18_finish_{exam_id}"):
            try:
                complete_full_exam(client, uid, exam_id, report)
                st.success("Your full-length exam and performance report have been saved.")
                st.session_state[f"phase18_completed_{exam_id}"] = report
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save final report: {type(exc).__name__}: {exc}")
    finished_report = st.session_state.get(f"phase18_completed_{exam_id}")
    if finished_report:
        st.subheader("Your full-exam performance report")
        st.metric("Listening and Reading average",
                  f"{finished_report['objective_average']}%" if finished_report.get("objective_average") is not None else "—")
        st.write("**Strengths:** " + (", ".join(finished_report.get("strengths") or []) or "More practice evidence needed"))
        st.write("**Priority actions:** " + (", ".join(finished_report.get("priority_actions") or []) or "Continue balanced practice"))
        st.caption(finished_report["disclaimer"])
