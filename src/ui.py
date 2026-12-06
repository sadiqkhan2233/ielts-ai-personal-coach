"""Reusable dashboard and navigation components."""
import streamlit as st
from datetime import date, datetime, timedelta, timezone
import plotly.graph_objects as go

from src.database import fetch_profile
from src.llm import test_groq_connection, review_grammar
from src.learning import create_today_plan, get_today_plan, save_grammar_errors
from src.agents import (
    crewai_runtime_status, collect_learner_context, run_learning_crew,
    save_learning_crew_result, get_latest_learning_crew_result,
)
from src.phase7 import (
    generate_vocabulary_pack, get_vocabulary, save_vocabulary, review_vocabulary,
    get_learning_analytics, build_full_mock_test, create_mock_record,
    complete_mock_record, save_mock_progress, get_latest_in_progress_mock, get_mock_history,
    summarise_mock_history,
)
from src.phase10 import get_personalised_readiness, get_personalised_weekly_report
from src.phase12 import build_exam_schedule, get_saved_exam_schedule, save_exam_schedule
from src.phase13 import apply_schedule_progress, save_schedule_progress, task_key
from src.phase14 import get_error_review_items, schedule_error_review
from src.phase15 import get_adaptive_recovery_plan
from src.phase17 import generate_writing_improvement_plan, render_writing_improvement_tracker
from src.phase19 import load_phase19_data, build_revision_plan, build_weekly_insights
from src.phase20 import build_readiness_report
from src.speech import (
    transcribe_audio, generate_listening_quiz, review_speaking_transcript,
    generate_listening_exercise, synthesize_listening_audio,
)


def render_sidebar(user, client) -> None:
    with st.sidebar:
        st.markdown("## 🎓 IELTS Coach")
        st.caption("PERSONAL ACADEMIC PREPARATION")
        st.divider()
        st.markdown("**Your workspace**")
        st.markdown("🏠 Dashboard")
        st.markdown("📚 Daily Learning Coach")
        st.markdown("✍️ Grammar & Writing Feedback")
        st.markdown("🎙️ Speaking Lab")
        st.markdown("🎧 Listening Lab")
        st.markdown("📖 Reading Lab")
        st.markdown("📝 Writing Lab")
        st.markdown("📒 Vocabulary & Revision")
        st.markdown("📊 Learning Analytics")
        st.markdown("🧪 Full IELTS Mock Test")
        st.divider()
        st.caption(f"Signed in as {getattr(user, 'email', '') or 'student'}")

        with st.expander("🔐 Change login password"):
            with st.form("change_password_form"):
                current_password = st.text_input("Current password", type="password")
                new_password = st.text_input("New password (at least 8 characters)", type="password")
                confirm_password = st.text_input("Confirm new password", type="password")
                change_submitted = st.form_submit_button("Update password", use_container_width=True)

            if change_submitted:
                if not current_password or not new_password or not confirm_password:
                    st.error("Complete all three password fields.")
                elif len(new_password) < 8:
                    st.error("Your new password must contain at least 8 characters.")
                elif new_password != confirm_password:
                    st.error("The new password and confirmation do not match.")
                elif current_password == new_password:
                    st.error("Choose a new password different from your current password.")
                else:
                    try:
                        email = getattr(user, "email", None)
                        if not email:
                            raise ValueError("The signed-in account email is unavailable.")
                        # Re-authenticate before changing credentials. This also
                        # establishes the current session on this rerun's client.
                        login = client.auth.sign_in_with_password({
                            "email": email,
                            "password": current_password,
                        })
                        if not login.session:
                            raise ValueError("Re-authentication did not return a session.")
                        st.session_state.auth_session = login.session
                        st.session_state.user = login.user
                        client.postgrest.auth(login.session.access_token)
                        client.auth.update_user({"password": new_password})
                        st.success("Your login password has been updated successfully.")
                    except Exception:
                        st.error("Password update failed. Check your current password and try again. If it continues, use Supabase password recovery.")

        if st.button("Sign out", use_container_width=True):
            st.session_state.user = None
            st.session_state.auth_session = None
            st.rerun()



def _render_listening(client, user, settings):
    st.subheader("🎧 Built-in IELTS Listening Practice")
    st.write("No audio upload is needed. Your AI tutor creates an original listening script, turns it into spoken audio, and prepares questions.")

    if not settings.groq_ready:
        st.warning("Configure GROQ_API_KEY in Streamlit Cloud secrets to generate listening exercises.")
        return

    left, right = st.columns(2)
    with left:
        difficulty = st.selectbox("Difficulty", ["Beginner", "Intermediate", "Advanced"], index=1)
    with right:
        section = st.selectbox("Listening context", [
            "Academic lecture", "University discussion", "Campus conversation",
            "Research presentation", "Student and tutor conversation"
        ])

    if st.button("Generate a new listening exercise", type="primary", use_container_width=True):
        with st.spinner("Your AI tutor is writing a listening exercise and creating the audio..."):
            try:
                exercise = generate_listening_exercise(settings.groq_api_key, settings.groq_model, difficulty, section)
                audio_bytes = synthesize_listening_audio(exercise["script"])
                st.session_state["built_listening_exercise"] = exercise
                st.session_state["built_listening_audio"] = audio_bytes
                st.session_state["built_listening_difficulty"] = difficulty
                st.session_state.pop("built_listening_result", None)
                st.success("Your new listening exercise is ready.")
            except Exception as exc:
                st.error(f"Could not create the listening exercise: {type(exc).__name__}: {exc}")

    exercise = st.session_state.get("built_listening_exercise")
    audio_bytes = st.session_state.get("built_listening_audio")
    if exercise and audio_bytes:
        st.markdown(f"### {exercise['title']}")
        st.caption(f"{exercise['section']} · {st.session_state.get('built_listening_difficulty', difficulty)}")
        st.audio(audio_bytes, format="audio/mp3")
        st.caption("Listen as many times as you need. The transcript and answer key stay hidden until you submit.")
        with st.form("built_listening_answers"):
            answers = []
            for i, question in enumerate(exercise["questions"]):
                st.markdown(f"**{i + 1}. {question['question']}**")
                answers.append(st.radio("Choose one answer", question["options"], index=None,
                    key=f"built_listen_{i}", label_visibility="collapsed"))
            submitted = st.form_submit_button("Submit listening answers", type="primary", use_container_width=True)

        if submitted:
            if any(answer is None for answer in answers):
                st.warning("Please answer all five questions before submitting.")
            else:
                questions = exercise["questions"]
                score = sum(answer == question["options"][question["correct_index"]]
                    for answer, question in zip(answers, questions))
                result = {
                    "score": score, "max_score": 5, "percentage": score * 20,
                    "details": [
                        {"question": question["question"], "your_answer": answer,
                         "correct_answer": question["options"][question["correct_index"]],
                         "explanation": question["explanation"],
                         "correct": answer == question["options"][question["correct_index"]]}
                        for answer, question in zip(answers, questions)
                    ],
                }
                st.session_state["built_listening_result"] = result
                try:
                    client.table("exercise_attempts").insert({
                        "user_id": str(user.id),
                        "submitted_answer": {"answers": answers, "exercise_title": exercise["title"],
                            "difficulty": st.session_state.get("built_listening_difficulty", difficulty)},
                        "objective_score": score, "max_score": 5, "feedback": result,
                    }).execute()
                    client.table("skill_scores").insert({
                        "user_id": str(user.id), "skill": "listening",
                        "score": score * 20, "score_type": "practice_percentage",
                    }).execute()
                    st.session_state["built_listening_saved"] = True
                except Exception as exc:
                    st.session_state["built_listening_saved"] = False
                    st.error(f"Your score was calculated but could not be saved: {type(exc).__name__}: {exc}")

        result = st.session_state.get("built_listening_result")
        if result:
            st.divider()
            st.metric("Your listening result", f"{result['score']}/5", f"{result['percentage']}%")
            if st.session_state.get("built_listening_saved"):
                st.success("Your result was saved to your learning history.")
            for i, detail in enumerate(result["details"], start=1):
                with st.expander(f"{'Correct' if detail['correct'] else 'Review'} · Question {i}"):
                    st.write(f"**Your answer:** {detail['your_answer']}")
                    st.write(f"**Correct answer:** {detail['correct_answer']}")
                    st.write(detail["explanation"])
            with st.expander("Read the transcript after completing the exercise"):
                st.write(exercise["script"])
    elif exercise and not audio_bytes:
        st.warning("The exercise script was generated, but its audio was not created. Select Generate a new listening exercise to retry.")

def _render_speaking(client, user, settings):
    st.subheader("🎙️ IELTS Speaking Practice")
    part = st.selectbox("Speaking part", [1, 2, 3], format_func=lambda n: {
        1: "Part 1 — Interview", 2: "Part 2 — Long turn", 3: "Part 3 — Discussion"}[n])
    prompts = {
        1: ["Do you work or are you a student?", "How do you usually spend your weekends?"],
        2: ["Describe a skill you would like to learn. Say what it is, why you want it, how you would learn it, and how it could help you."],
        3: ["How has technology changed the way people learn?", "Should universities focus more on practical skills or theory?"]
    }
    prompt = st.selectbox("Practice question", prompts[part], key=f"speaking_prompt_{part}")
    if part == 2:
        st.info("Take up to one minute to prepare, then speak for one to two minutes.")
    recording = st.audio_input("Record your answer")
    if recording:
        st.audio(recording)
        if st.button("Transcribe and review answer", type="primary"):
            with st.spinner("Transcribing and reviewing your response..."):
                try:
                    transcript = transcribe_audio(settings.groq_api_key, settings.groq_stt_model,
                        recording.getvalue(), "speaking_answer.wav", recording.type or "audio/wav")
                    feedback = review_speaking_transcript(settings.groq_api_key, settings.groq_model, prompt, transcript, part)
                    st.session_state["speaking_transcript"] = transcript
                    st.session_state["speaking_feedback"] = feedback
                    st.session_state["speaking_prompt_saved"] = prompt
                    try:
                        client.table("speaking_sessions").insert({"user_id": str(user.id), "part": part,
                            "prompt": prompt, "transcript": transcript, "feedback": feedback,
                            "audio_metrics": {"transcript_based_feedback": True, "pronunciation_assessed": False}}).execute()
                        st.session_state["speaking_saved"] = True
                    except Exception as exc:
                        st.error(f"Feedback ready, but saving failed: {type(exc).__name__}: {exc}")
                except Exception as exc:
                    st.error(f"Speaking review failed: {type(exc).__name__}: {exc}")
    feedback = st.session_state.get("speaking_feedback")
    if feedback:
        st.markdown(f"**Question:** {st.session_state.get('speaking_prompt_saved', '')}")
        st.markdown("#### Your transcript")
        st.write(st.session_state.get("speaking_transcript", ""))
        if st.session_state.get("speaking_saved"):
            st.success("Your speaking session was saved.")
        for label, key in [("Relevance", "response_relevance"), ("Fluency and coherence", "fluency_coherence"),
            ("Vocabulary", "lexical_resource"), ("Grammar", "grammar_range_accuracy"),
            ("Pronunciation limitation", "pronunciation_note")]:
            with st.expander(label):
                st.write(feedback.get(key, ""))
        st.markdown("**Strengths**")
        for item in feedback.get("strengths", []):
            st.markdown(f"- {item}")
        st.markdown("**Areas to improve**")
        for item in feedback.get("improvements", []):
            st.markdown(f"- {item}")
        st.markdown("#### Improved sample answer")
        st.write(feedback.get("sample_upgrade", ""))
        st.caption("Feedback is based on the transcript, not an official IELTS score. Pronunciation cannot be reliably assessed from text.")



def render_learning_center(client, user, settings, profile) -> None:
    st.divider()
    st.header("📚 Your AI Learning Coach")
    if not settings.groq_ready:
        st.warning("Add GROQ_API_KEY in Streamlit Cloud secrets to use the AI learning coach.")
        return

    target = float(profile.get("target_band") or settings.target_band)
    minutes = int(profile.get("daily_goal_minutes") or settings.daily_goal_minutes)
    language = profile.get("preferred_explanation_language") or "English"
    lesson_tab, grammar_tab = st.tabs(["Today's adaptive lesson", "Grammar & sentence coach"])

    with lesson_tab:
        st.write(f"**Today's goal:** {minutes} minutes · **Target:** Band {target:.1f} · **Explanations:** {language}")
        try:
            plan = get_today_plan(client, str(user.id))
        except Exception as exc:
            plan = None
            st.error(f"Could not load today's saved lesson: {type(exc).__name__}: {exc}")
        if plan:
            lesson = plan.get("plan_data") or {}
            st.success("Your lesson is saved for today. Your plan will remain available when you return.")
            st.subheader(lesson.get("title", "Today's IELTS study plan"))
            st.caption(f"Level: {lesson.get('level', 'Personalised practice')} · Status: {plan.get('status', 'planned')}")
            st.write(lesson.get("objective", ""))
            for index, segment in enumerate(lesson.get("segments", []), start=1):
                with st.expander(f"{index}. {segment.get('title', 'Study activity')} · {segment.get('duration_minutes', 0)} min", expanded=index == 1):
                    st.caption(f"Skill: {segment.get('skill', 'Language')}")
                    st.write(segment.get("instructions", ""))
                    st.markdown("**Your practice**")
                    st.write(segment.get("practice", ""))
                    st.markdown("**Success criteria**")
                    st.write(segment.get("success_criteria", ""))
            st.markdown(f"**Grammar focus:** {lesson.get('grammar_focus', '')}")
            if lesson.get("vocabulary"):
                st.markdown("**Today's vocabulary**")
                for item in lesson["vocabulary"]:
                    st.markdown(f"- **{item.get('word', '')}** — {item.get('meaning', '')}  \n  *{item.get('example', '')}*")
            st.info(f"Reflection: {lesson.get('reflection_question', 'What did you learn today?')}")
        else:
            st.write("Generate a fresh lesson based on your target band, daily study time and saved writing errors.")
            if st.button("Generate today's adaptive lesson", type="primary", use_container_width=True):
                with st.spinner("Your AI tutor is preparing today's study plan..."):
                    try:
                        saved = create_today_plan(client, str(user.id), settings, target, minutes, language)
                        st.session_state["today_plan_created"] = saved.get("id")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lesson generation failed: {type(exc).__name__}: {exc}")

    with grammar_tab:
        st.write("Write a few English sentences. Your AI tutor will correct grammar, punctuation and word choice, then save recurring issues in your private error notebook.")
        with st.form("grammar_review_form"):
            learner_text = st.text_area(
                "Your English text",
                placeholder="Although studying abroad is challenging, it can provide valuable academic and professional opportunities.",
                height=160,
            )
            submitted = st.form_submit_button("Review my writing", type="primary", use_container_width=True)
        if submitted:
            if len(learner_text.strip()) < 8:
                st.warning("Please enter at least one complete sentence.")
            elif len(learner_text) > 5000:
                st.warning("Please keep each submission under 5,000 characters.")
            else:
                with st.spinner("Your AI tutor is reviewing your writing..."):
                    try:
                        feedback = review_grammar(settings.groq_api_key, settings.groq_model, learner_text.strip(), language)
                        st.session_state["latest_grammar_feedback"] = feedback
                        saved_count = save_grammar_errors(client, str(user.id), learner_text.strip(), feedback)
                        st.session_state["latest_grammar_saved_count"] = saved_count
                    except Exception as exc:
                        st.error(f"Writing review failed: {type(exc).__name__}: {exc}")
        feedback = st.session_state.get("latest_grammar_feedback")
        if feedback:
            st.markdown("#### Corrected version")
            st.success(feedback["corrected_text"])
            st.markdown("#### More natural academic version")
            st.write(feedback["improved_version"])
            if feedback.get("strengths"):
                st.markdown("**What you did well**")
                for strength in feedback["strengths"]:
                    st.markdown(f"- {strength}")
            if feedback.get("issues"):
                st.markdown("**Corrections and explanations**")
                for issue in feedback["issues"]:
                    with st.expander(f"{issue.get('category', 'Language')} — {issue.get('original', '')}"):
                        st.markdown(f"**Correction:** {issue.get('correction', '')}")
                        st.write(issue.get("explanation", ""))
            else:
                st.info("No clear grammar errors were identified in this short sample.")
            st.markdown("**Practice this:**")
            st.write(feedback["practice_question"])
            st.caption(f"{st.session_state.get('latest_grammar_saved_count', 0)} writing issue(s) saved to your private error notebook. Feedback is practice guidance, not an official IELTS score.")



def _render_reading(client, user, settings):
    from src.academic import generate_reading_practice
    st.subheader("📖 IELTS Academic Reading")
    st.write("Practise with original AI-generated academic passages and eight comprehension questions.")
    if not settings.groq_ready:
        st.warning("Configure GROQ_API_KEY in Streamlit Cloud secrets to use Reading practice.")
        return
    c1, c2 = st.columns(2)
    with c1:
        difficulty = st.selectbox("Reading difficulty", ["Beginner", "Intermediate", "Advanced"], index=1)
    with c2:
        topic = st.selectbox("Passage topic", ["Science and technology", "Education", "Environment",
            "Health and society", "History and culture", "Business and economics"])
    if st.button("Generate reading passage", type="primary", use_container_width=True):
        with st.spinner("Your AI tutor is preparing a passage and questions..."):
            try:
                exercise = generate_reading_practice(settings.groq_api_key, settings.groq_model, difficulty, topic)
                st.session_state["reading_exercise"] = exercise
                st.session_state.pop("reading_result", None)
                st.session_state["reading_saved"] = False
            except Exception as exc:
                st.error(f"Reading exercise failed: {type(exc).__name__}: {exc}")
    exercise = st.session_state.get("reading_exercise")
    if exercise:
        st.markdown(f"### {exercise['title']}")
        st.caption(f"{exercise['topic']} · {st.session_state.get('reading_difficulty', difficulty)}")
        with st.expander("Open reading passage", expanded=True):
            st.write(exercise["passage"])
        with st.form("reading_answers"):
            answers = []
            for i, q in enumerate(exercise["questions"]):
                st.markdown(f"**{i+1}. [{q.get('type','question').replace('_',' ').title()}] {q['question']}**")
                answers.append(st.radio("Choose one answer", q["options"], index=None,
                    key=f"reading_answer_{i}", label_visibility="collapsed"))
            submitted = st.form_submit_button("Submit reading answers", type="primary", use_container_width=True)
        if submitted:
            if any(a is None for a in answers):
                st.warning("Please answer all eight questions.")
            else:
                qs = exercise["questions"]
                score = sum(a == q["options"][q["correct_index"]] for a, q in zip(answers, qs))
                result = {"score": score, "max_score": 8, "percentage": round(score / 8 * 100),
                    "details": [{"question": q["question"], "your_answer": a,
                    "correct_answer": q["options"][q["correct_index"]],
                    "explanation": q["explanation"], "correct": a == q["options"][q["correct_index"]]}
                    for a, q in zip(answers, qs)]}
                st.session_state["reading_result"] = result
                try:
                    client.table("exercise_attempts").insert({"user_id": str(user.id),
                        "submitted_answer": {"answers": answers, "title": exercise["title"]},
                        "objective_score": score, "max_score": 8, "feedback": result}).execute()
                    client.table("skill_scores").insert({"user_id": str(user.id), "skill": "reading",
                        "score": score / 8 * 100, "score_type": "practice_percentage"}).execute()
                    st.session_state["reading_saved"] = True
                except Exception as exc:
                    st.error(f"Score calculated, but saving failed: {type(exc).__name__}: {exc}")
        result = st.session_state.get("reading_result")
        if result:
            st.divider()
            st.metric("Reading result", f"{result['score']}/8", f"{result['percentage']}%")
            if st.session_state.get("reading_saved"):
                st.success("Your reading result was saved.")
            for i, detail in enumerate(result["details"], 1):
                with st.expander(f"{'Correct' if detail['correct'] else 'Review'} · Question {i}"):
                    st.write(f"Your answer: {detail['your_answer']}")
                    st.write(f"Correct answer: {detail['correct_answer']}")
                    st.write(detail["explanation"])


def _render_writing(client, user, settings, profile):
    from src.academic import review_academic_writing
    st.subheader("📝 IELTS Academic Writing")
    task = st.radio("Choose your writing task", ["Task 1 — Academic report", "Task 2 — Essay"], horizontal=True)
    task_type = "task_1" if task.startswith("Task 1") else "task_2"
    if task_type == "task_1":
        prompt = st.selectbox("Choose a Task 1 prompt", [
            "The table below shows the percentage of commuters using four forms of transport in a city in 2000 and 2020. Summarise the information by selecting and reporting the main features, and make comparisons where relevant. Data: Car 48% to 35%; Bus 25% to 30%; Train 15% to 22%; Bicycle 12% to 13%.",
            "The line graph shows the number of international students at a university from 2010 to 2020. Summarise the main trends and compare relevant information. Data: 2010 1,200; 2012 1,450; 2014 1,700; 2016 1,650; 2018 2,100; 2020 2,500."
        ])
        minimum = 150
        st.info("Write a factual report. Include an overview and comparisons; do not give opinions.")
    else:
        prompt = st.selectbox("Choose a Task 2 essay question", [
            "Some people believe universities should focus on practical skills, while others think academic theory is more important. Discuss both views and give your opinion.",
            "Technology has changed the way people learn. Do the advantages of technology in education outweigh the disadvantages?",
            "Many cities face increasing traffic congestion. What are the causes, and what measures can governments and individuals take to solve this problem?"
        ])
        minimum = 250
        st.info("Develop a clear position, explain your ideas and support them with relevant examples.")
    st.markdown("**Your task prompt**")
    st.write(prompt)
    language = profile.get("preferred_explanation_language") or "English"
    with st.form("academic_writing_form"):
        response_text = st.text_area("Write your answer in English", height=320,
            placeholder="Write your complete IELTS response here...")
        count = len(response_text.split()) if response_text else 0
        st.caption(f"Word count: {count} · Recommended minimum: {minimum} words")
        submitted = st.form_submit_button("Review my IELTS writing", type="primary", use_container_width=True)
    if submitted:
        count = len(response_text.split())
        if count < 30:
            st.warning("Please write at least 30 words so the tutor has enough text to review.")
        elif count > 5000:
            st.warning("Please keep your response under 5,000 words.")
        elif not settings.groq_ready:
            st.error("Groq is not configured. Add GROQ_API_KEY in Streamlit secrets.")
        else:
            with st.spinner("Your AI tutor is reviewing the four IELTS Writing criteria..."):
                try:
                    feedback = review_academic_writing(settings.groq_api_key, settings.groq_model,
                        task_type, prompt, response_text.strip(), language)
                    try:
                        feedback["phase17_improvement_plan"] = generate_writing_improvement_plan(
                            settings.groq_api_key, settings.groq_model, task_type,
                            prompt, response_text.strip(), feedback
                        )
                    except Exception as plan_exc:
                        st.warning(f"Your four-criterion feedback is ready, but the extra rewrite plan could not be generated: {type(plan_exc).__name__}: {plan_exc}")
                    st.session_state["academic_writing_feedback"] = feedback
                    st.session_state["academic_writing_text"] = response_text.strip()
                    st.session_state["academic_writing_prompt"] = prompt
                    try:
                        client.table("writing_submissions").insert({
                            "user_id": str(user.id), "task_type": task_type, "prompt": prompt,
                            "response_text": response_text.strip(), "word_count": count,
                            "criterion_feedback": feedback, "is_unofficial_estimate": True,
                        }).execute()
                        client.table("skill_scores").insert({"user_id": str(user.id),
                            "skill": "writing", "score": None, "score_type": "criterion_feedback_completed"}).execute()
                        st.session_state["academic_writing_saved"] = True
                    except Exception as exc:
                        st.session_state["academic_writing_saved"] = False
                        st.error(f"Feedback is ready, but saving failed: {type(exc).__name__}: {exc}")
                except Exception as exc:
                    st.error(f"Writing review failed: {type(exc).__name__}: {exc}")
    feedback = st.session_state.get("academic_writing_feedback")
    if feedback:
        st.divider()
        st.markdown("### Your writing feedback")
        if st.session_state.get("academic_writing_saved"):
            st.success("Your writing submission was saved to your history.")
        st.metric("Reviewed word count", feedback.get("word_count", len(st.session_state.get("academic_writing_text", "").split())))
        st.info(feedback.get("word_count_guidance", ""))
        criteria = [
            ("Task achievement / response", "task_achievement_or_response"),
            ("Coherence and cohesion", "coherence_and_cohesion"),
            ("Lexical resource", "lexical_resource"),
            ("Grammatical range and accuracy", "grammatical_range_and_accuracy"),
        ]
        for label, key in criteria:
            with st.expander(label, expanded=True):
                st.write(feedback.get(key, ""))
        st.markdown("**Strengths**")
        for item in feedback.get("strengths", []):
            st.markdown(f"- {item}")
        st.markdown("**Priority improvements**")
        for item in feedback.get("priority_improvements", []):
            st.markdown(f"- {item}")
        st.markdown("**Corrected excerpt**")
        st.write(feedback.get("corrected_excerpt", ""))
        st.markdown("**Improved sample**")
        st.write(feedback.get("improved_sample", ""))
        st.success(feedback.get("overall_guidance", ""))
        plan = feedback.get("phase17_improvement_plan")
        if plan:
            st.markdown("### Your personalised rewrite exercise")
            st.markdown(f"**Focus area:** {plan.get('focus_area', 'Writing improvement')}")
            st.write(plan.get("diagnosis", ""))
            st.markdown("**10–15 minute practice task**")
            st.write(plan.get("practice_task", ""))
            st.markdown("**Model revision**")
            st.write(plan.get("model_revision", ""))
            st.markdown("**Self-check before resubmitting**")
            for question in plan.get("self_checklist", []):
                st.markdown(f"- {question}")
            st.caption(plan.get("disclaimer", "Practice guidance only; not an official IELTS assessment."))
        st.caption("This is AI-generated formative feedback, not an official IELTS score or examiner assessment.")

    render_writing_improvement_tracker(client, user)


def render_agent_studio(client, user, settings, profile) -> None:
    """Render the optional five-agent CrewAI learning studio."""
    st.divider()
    st.header("🤖 CrewAI Multi-Agent Learning Studio")
    st.write(
        "Five specialist agents collaborate to diagnose your recent practice, "
        "prepare today's study plan, coach your skills and recommend how future "
        "practice should adapt."
    )
    status = crewai_runtime_status()
    if not status["available"]:
        st.info(
            "The existing IELTS features remain available. The multi-agent studio "
            "needs a compatible Python deployment with CrewAI installed. "
            + status["reason"]
        )
        st.caption(
            "In Streamlit Community Cloud, open Manage app → Settings and select "
            "Python 3.12 (or another supported 3.10–3.13 version), then redeploy. "
            "The CrewAI dependency is included conditionally in requirements.txt."
        )
        return
    if not settings.groq_ready:
        st.warning("Add GROQ_API_KEY in Streamlit Cloud secrets before running the agents.")
        return

    target = float(profile.get("target_band") or settings.target_band)
    minutes = int(profile.get("daily_goal_minutes") or settings.daily_goal_minutes)
    language = profile.get("preferred_explanation_language") or "English"
    st.caption(
        f"Target band: {target:.1f} · Daily study time: {minutes} minutes · "
        f"Explanation language: {language}"
    )

    latest = get_latest_learning_crew_result(client, str(user.id))
    if latest:
        with st.expander("Your latest saved multi-agent plan", expanded=False):
            st.caption(f"Created: {latest.get('created_at', 'Previously saved')}")
            saved_result = latest.get("activity_data") or {}
            st.write(saved_result.get("diagnostic_summary", ""))
            st.markdown("**Recommended daily activities**")
            for item in saved_result.get("daily_plan", []):
                st.markdown(
                    f"- **{item.get('title', 'Practice')}** · "
                    f"{item.get('duration_minutes', 0)} min · {item.get('skill', '')}"
                )

    if st.button(
        "Run my five-agent learning assessment",
        type="primary",
        use_container_width=True,
        help="Uses your recent saved IELTS results and creates a new personalised plan.",
    ):
        with st.spinner(
            "The diagnostic, planning, coaching, adaptive-learning and evaluation agents are collaborating..."
        ):
            try:
                context = collect_learner_context(client, str(user.id))
                result = run_learning_crew(
                    settings.groq_api_key,
                    settings.groq_model,
                    context,
                    target,
                    minutes,
                    language,
                )
                saved = save_learning_crew_result(
                    client, str(user.id), result, minutes
                )
                st.session_state["latest_crewai_result"] = result
                st.session_state["latest_crewai_activity_id"] = saved.get("id")
                st.success("Your multi-agent learning plan was generated and saved.")
            except Exception as exc:
                st.error(
                    f"Multi-agent workflow failed: {type(exc).__name__}: {exc}"
                )

    result = st.session_state.get("latest_crewai_result")
    if result:
        st.divider()
        st.subheader("Your multi-agent learning report")
        st.write(result.get("diagnostic_summary", ""))
        st.markdown("**Your strengths**")
        for item in result.get("strengths", []):
            st.markdown(f"- {item}")
        st.markdown("**Priority areas to improve**")
        for item in result.get("priority_gaps", []):
            st.markdown(f"- {item}")
        st.info(f"Recommended focus: {result.get('focus_skill', 'Language practice')}")
        st.markdown("**Today's personalised study plan**")
        for index, item in enumerate(result.get("daily_plan", []), start=1):
            with st.expander(
                f"{index}. {item.get('title', 'Practice')} · "
                f"{item.get('duration_minutes', 0)} min",
                expanded=index == 1,
            ):
                st.caption(f"Skill: {item.get('skill', '')}")
                st.write(item.get("instructions", ""))
                st.markdown("**Practice**")
                st.write(item.get("practice", ""))
                st.markdown("**Success criteria**")
                st.write(item.get("success_criteria", ""))
        st.markdown("**Skill coaching**")
        for item in result.get("skill_coaching", []):
            if isinstance(item, dict):
                with st.expander(str(item.get("skill", "Skill coaching"))):
                    st.write(item.get("guidance", ""))
                    st.markdown("**Mini exercise**")
                    st.write(item.get("mini_exercise", ""))
        st.markdown("**How your learning will adapt**")
        for item in result.get("adaptive_strategy", []):
            st.markdown(f"- {item}")
        st.markdown("**Progress evaluation**")
        st.write(result.get("progress_summary", ""))
        st.info(result.get("next_review_recommendation", ""))
        st.caption(result.get("disclaimer", "AI-generated practice guidance, not an official IELTS score."))




def render_vocabulary_lab(client, user, settings, profile):
    st.divider()
    st.header("📒 Vocabulary Builder & Spaced Repetition")
    st.write("Build academic vocabulary, save useful words and revise them on a spaced schedule.")
    language = profile.get("preferred_explanation_language") or "Urdu"
    topic = st.selectbox("Vocabulary topic", [
        "General Academic", "Education", "Accounting and Finance", "Technology",
        "Environment", "Health and Society", "Research and Science"
    ], key="vocab_topic")
    if st.button("Generate 8 academic words", type="primary", disabled=not settings.groq_ready):
        with st.spinner("Preparing useful academic vocabulary with examples and Urdu explanations..."):
            try:
                pack = generate_vocabulary_pack(settings.groq_api_key, settings.groq_model, topic, language, 8)
                st.session_state["phase7_vocab_pack"] = pack
            except Exception as exc:
                st.error(f"Vocabulary generation failed: {type(exc).__name__}: {exc}")
    pack = st.session_state.get("phase7_vocab_pack", [])
    if pack:
        st.markdown("**Generated vocabulary pack**")
        for i, item in enumerate(pack):
            with st.expander(f"{item['word']} — {item['meaning']}", expanded=i == 0):
                st.write(f"**Example:** {item['example_sentence']}")
                st.write(f"**اردو:** {item['urdu_explanation']}")
                if st.button("Save this word", key=f"save_vocab_{i}"):
                    try:
                        save_vocabulary(client, str(user.id), **item)
                        st.success(f"{item['word']} saved to your vocabulary bank.")
                    except Exception as exc:
                        st.error(f"Could not save word: {type(exc).__name__}: {exc}")
    with st.expander("Add a word manually"):
        with st.form("manual_vocabulary_form"):
            word = st.text_input("Word or phrase")
            meaning = st.text_input("English meaning")
            example = st.text_area("Example sentence")
            urdu = st.text_input("Urdu explanation")
            submitted = st.form_submit_button("Save vocabulary")
        if submitted:
            try:
                save_vocabulary(client, str(user.id), word, meaning, example, urdu)
                st.success("Vocabulary saved.")
            except Exception as exc:
                st.error(f"Could not save vocabulary: {type(exc).__name__}: {exc}")

    try:
        due = get_vocabulary(client, str(user.id), due_only=True, limit=100)
        all_words = get_vocabulary(client, str(user.id), limit=200)
    except Exception as exc:
        due, all_words = [], []
        st.error(f"Could not load vocabulary: {type(exc).__name__}: {exc}")
    st.divider()
    st.subheader(f"Daily revision · {len(due)} due")
    if due:
        for item in due[:20]:
            with st.container(border=True):
                st.markdown(f"### {item['word']}")
                st.write(item.get("meaning", ""))
                if item.get("example_sentence"):
                    st.caption(item["example_sentence"])
                if item.get("urdu_explanation"):
                    st.write(f"اردو: {item['urdu_explanation']}")
                st.caption(f"Current interval: {item.get('review_interval_days', 1)} day(s)")
                cols = st.columns(4)
                for col, rating in zip(cols, ["Again", "Hard", "Good", "Easy"]):
                    if col.button(rating, key=f"review_{item['id']}_{rating}", use_container_width=True):
                        try:
                            review_vocabulary(client, str(user.id), item["id"], rating,
                                              item.get("review_interval_days") or 1)
                            st.success(f"Next review scheduled using '{rating}'.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Review update failed: {type(exc).__name__}: {exc}")
    else:
        st.success("No vocabulary is due right now. Add words or return when your next revision is due.")
    with st.expander(f"Your saved vocabulary ({len(all_words)} words)"):
        for item in all_words:
            st.markdown(f"**{item['word']}** — {item.get('meaning', '')}")
            st.caption(f"Next review: {item.get('next_review_at') or 'Due now'}")


def render_learning_analytics(client, user):
    st.divider()
    st.header("📊 Your Learning Analytics")
    st.write("Progress is calculated from your saved practice records. Missing scores are shown as unavailable, not zero.")
    try:
        data = get_learning_analytics(client, str(user.id))
    except Exception as exc:
        st.error(f"Analytics could not be loaded: {type(exc).__name__}: {exc}")
        return

    # Phase 10: evidence-based readiness and weekly report.
    profile = fetch_profile(client, str(user.id)) or {}
    target = float(profile.get("target_band") or 7.0)
    st.subheader("🎯 Personalised exam-readiness")
    try:
        readiness = get_personalised_readiness(client, str(user.id), target)
        r1, r2, r3 = st.columns(3)
        r1.metric("Your target band", f"{readiness['target_band']:.1f}")
        r2.metric("Recent skill coverage", f"{readiness['covered_skills']}/4")
        r3.metric("Evidence coverage", f"{readiness['coverage_percentage']}%")
        st.info(f"**{readiness['status']}** — {readiness['guidance']}")
        readiness_cols = st.columns(2)
        labels = {"listening": "Listening", "reading": "Reading",
                  "writing": "Writing", "speaking": "Speaking"}
        for index, skill in enumerate(("listening", "reading", "writing", "speaking")):
            item = readiness["skills"][skill]
            with readiness_cols[index % 2]:
                st.markdown(f"**{labels[skill]}** · {item['evidence_status']}")
                st.caption(
                    f"{item['recent_practice_count']} record(s) in the last 30 days · "
                    f"Last practice: {item['last_practised'] or 'Not recorded'}"
                )
        st.caption(readiness["disclaimer"])
    except Exception as exc:
        st.warning(f"Readiness summary is temporarily unavailable: {type(exc).__name__}: {exc}")

    st.subheader("📅 Your weekly progress report")
    try:
        weekly = get_personalised_weekly_report(client, str(user.id))
        wcols = st.columns(4)
        wcols[0].metric("Study minutes logged", weekly["study_minutes_logged"])
        wcols[1].metric("Completed activities", weekly["completed_activities"])
        wcols[2].metric("Writing submissions", weekly["writing_submissions"])
        wcols[3].metric("Speaking sessions", weekly["speaking_sessions"])
        st.caption(
            f"Report window: {weekly['week_start']} to {weekly['week_end']} · "
            f"{weekly['practice_scores_saved']} saved skill score(s) · "
            f"{weekly['completed_mock_tests']} completed mock test(s)"
        )
        st.write("**Practice records by skill**")
        st.dataframe(
            [{"Skill": skill.title(), "Saved records": count}
             for skill, count in weekly["skill_practice_records"].items()],
            use_container_width=True, hide_index=True
        )
    except Exception as exc:
        st.warning(f"Weekly report is temporarily unavailable: {type(exc).__name__}: {exc}")

    cols = st.columns(4)
    cols[0].metric("Vocabulary", data["vocabulary_total"])
    cols[1].metric("Due for revision", data["vocabulary_due"])
    cols[2].metric("Study minutes logged", data["completed_minutes"])
    cols[3].metric("Mock tests completed", data["mock_tests_completed"])
    labels = {"listening": "Listening", "reading": "Reading", "writing": "Writing", "speaking": "Speaking"}
    st.subheader("Latest practice scores")
    st.caption("Compact view · percentages are based only on saved numeric assessments.")
    skill_items = list(data["skills"].items())
    for start in range(0, len(skill_items), 2):
        row_cols = st.columns(2)
        for col, (skill, result) in zip(row_cols, skill_items[start:start + 2]):
            latest = result["latest_score"]
            with col:
                if latest is None:
                    st.markdown(f"**{labels[skill]}** · Not assessed")
                    st.progress(0.0)
                    st.caption(f"{result['attempts']} saved score(s)")
                else:
                    score = max(0.0, min(100.0, float(latest)))
                    st.markdown(f"**{labels[skill]}** · {score:.1f}%")
                    st.progress(score / 100.0)
                    st.caption(f"{result['attempts']} saved score(s)")
    st.subheader("Study activity")
    st.write(f"Completed activities: **{data['activities_completed']} / {data['activities_total']}**")
    st.write(f"Completed study time: **{data['completed_minutes']} minutes** · Allocated: **{data['allocated_minutes']} minutes**")
    if data["error_categories"]:
        st.subheader("Recurring language issues")
        st.dataframe([{"Error category": key, "Recorded recurrence count": value}
                      for key, value in data["error_categories"]], use_container_width=True, hide_index=True)
    if data["mock_history"]:
        st.subheader("Recent completed mock tests")
        for item in data["mock_history"]:
            results = item.get("results") or {}
            st.caption(f"{item.get('completed_at') or item.get('created_at')} · {results.get('objective_percentage', '—')}% objective score")


def _score_mock_questions(questions, answers):
    if not isinstance(answers, list) or len(answers) != len(questions) or any(x is None for x in answers):
        raise ValueError("Please answer every question before submitting this section.")
    details = []
    score = 0
    for question, answer in zip(questions, answers):
        correct = question["options"][question["correct_index"]]
        matched = answer == correct
        score += int(matched)
        details.append({"question": question["question"], "your_answer": answer,
                        "correct_answer": correct, "correct": matched,
                        "explanation": question.get("explanation", "")})
    return {"score": score, "max_score": len(questions), "percentage": round(score / len(questions) * 100),
            "details": details}


def _save_mock_section(client, user_id, test_id, test, section, result):
    short = {"listening": "l", "reading": "r", "writing": "w", "speaking": "s"}.get(section, section)
    key = f"mock_{short}_result_{test_id}"
    st.session_state[key] = result
    progress = {"timers": st.session_state.get(f"mock_timers_{test_id}", {})}
    for name in ("l", "r", "w", "s"):
        value = st.session_state.get(f"mock_{name}_result_{test_id}")
        if value:
            progress[name] = value
    save_mock_progress(client, user_id, test_id, test, progress)


def _mock_timer_remaining(deadline):
    if not deadline:
        return None
    try:
        end = datetime.fromisoformat(deadline.replace('Z', '+00:00'))
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        return max(0, int((end - datetime.now(timezone.utc)).total_seconds()))
    except (TypeError, ValueError):
        return None


@st.fragment(run_every='1s')
def _render_mock_countdown(section_label, deadline):
    remaining = _mock_timer_remaining(deadline)
    if remaining is None:
        st.caption('Timer unavailable. Restart this section timer.')
        return
    minutes, seconds = divmod(remaining, 60)
    st.metric(f'{section_label} time remaining', f'{minutes:02d}:{seconds:02d}')
    if remaining == 0:
        st.error('Time is up. This timed section is closed.')


def _start_mock_timer(client, user_id, test_id, test, section, minutes):
    timers_key = f'mock_timers_{test_id}'
    timers = dict(st.session_state.get(timers_key, {}))
    now = datetime.now(timezone.utc)
    timers[section] = {'started_at': now.isoformat(), 'deadline': (now + timedelta(minutes=minutes)).isoformat(), 'duration_minutes': minutes}
    st.session_state[timers_key] = timers
    progress = {'timers': timers}
    for short in ('l', 'r', 'w', 's'):
        result = st.session_state.get(f'mock_{short}_result_{test_id}')
        if result:
            progress[short] = result
    save_mock_progress(client, user_id, test_id, test, progress)


def _mock_section_expired(test_id, section):
    timer = st.session_state.get(f'mock_timers_{test_id}', {}).get(section)
    return bool(timer and _mock_timer_remaining(timer.get('deadline')) == 0)


def _render_mock_section_timer(client, user_id, test_id, test, section, label, minutes):
    timer = st.session_state.get(f'mock_timers_{test_id}', {}).get(section)
    if timer and _mock_timer_remaining(timer.get('deadline')) is not None:
        _render_mock_countdown(label, timer['deadline'])
        if _mock_timer_remaining(timer['deadline']) == 0:
            if st.button(f'Restart {label} timer', key=f'mock_restart_{section}_{test_id}'):
                _start_mock_timer(client, user_id, test_id, test, section, minutes)
                st.rerun()
    else:
        st.caption(f'Timed section · {minutes} minutes')
        if st.button(f'Start {label} timer', key=f'mock_start_{section}_{test_id}'):
            _start_mock_timer(client, user_id, test_id, test, section, minutes)
            st.rerun()


def _render_mock_history(client, user_id):
    """Display persisted mock summaries and expandable skill feedback."""
    try:
        records = get_mock_history(client, user_id, 10)
        summaries = summarise_mock_history(records)
    except Exception as exc:
        st.warning(f"Mock history is temporarily unavailable: {type(exc).__name__}: {exc}")
        return
    if not summaries:
        st.caption("Your completed mock-test reports will appear here.")
        return

    completed = [item for item in summaries if item["status"] == "completed"]
    st.markdown("### Your mock-test history")
    if completed:
        latest = completed[0]
        c1, c2, c3 = st.columns(3)
        c1.metric("Completed mocks", len(completed))
        c2.metric("Latest objective average",
                  f"{latest['objective_percentage']}%" if latest["objective_percentage"] is not None else "Not available")
        c3.metric("Latest Listening / Reading",
                  f"{latest['listening_percentage']}% / {latest['reading_percentage']}%"
                  if latest["listening_percentage"] is not None and latest["reading_percentage"] is not None
                  else "Not available")
    for index, item in enumerate(summaries, start=1):
        label = f"Mock {index} · {item['status'].replace('_', ' ').title()} · {item['completed_at'] or item['started_at'] or 'Date unavailable'}"
        with st.expander(label):
            if item["status"] != "completed":
                st.info(f"{item['sections_completed']}/4 sections submitted. {item['disclaimer']}")
                continue
            cols = st.columns(3)
            cols[0].metric("Objective average", f"{item['objective_percentage']}%" if item["objective_percentage"] is not None else "—")
            cols[1].metric("Listening", f"{item['listening_percentage']}%" if item["listening_percentage"] is not None else "—")
            cols[2].metric("Reading", f"{item['reading_percentage']}%" if item["reading_percentage"] is not None else "—")
            if item["writing_word_count"] is not None:
                st.caption(f"Writing response: {item['writing_word_count']} words")
            if item["writing_guidance"]:
                st.markdown("**Writing feedback**")
                st.write(item["writing_guidance"])
            if item["speaking_guidance"]:
                st.markdown("**Speaking feedback**")
                st.write(item["speaking_guidance"])
            if item["speaking_transcript"]:
                st.markdown("**Saved Speaking transcript**")
                st.write(item["speaking_transcript"])
            if item["disclaimer"]:
                st.caption(item["disclaimer"])

def render_mock_test_centre(client, user, settings, profile):
    st.divider()
    st.header("🧪 IELTS Academic Mock Test Centre")
    st.write("An original four-skill practice simulation. Objective sections are automatically scored; Writing and Speaking receive AI formative feedback.")
    st.warning("This is a practice simulation, not an official IELTS test. Section timers are scaled practice limits, not official IELTS exam timings.")
    uid = str(user.id)
    _render_mock_history(client, uid)
    try:
        active = get_latest_in_progress_mock(client, uid)
    except Exception as exc:
        st.error(f"Could not load your active mock: {type(exc).__name__}: {exc}")
        return
    if active:
        test_id = active["id"]
        test = (active.get("results") or {}).get("test") or {}
        st.info(f"An unfinished mock test is available (started {active.get('started_at', '')}). Continue below.")
    else:
        test_id = None
        test = None
    if not active and st.button("Generate and start a full Academic mock test", type="primary",
                                disabled=not settings.groq_ready, use_container_width=True):
        with st.spinner("Generating original Listening and Reading papers..."):
            try:
                test = build_full_mock_test(settings.groq_api_key, settings.groq_model)
                active = create_mock_record(client, uid, test)
                st.session_state["phase7_active_mock_id"] = active["id"]
                st.success("Your full mock test is ready and saved.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not generate mock test: {type(exc).__name__}: {exc}")
    if not active:
        try:
            history = get_mock_history(client, uid, 10)
            if history:
                st.caption(f"Your mock-test history: {len(history)} saved test(s), including unfinished tests.")
        except Exception:
            pass
        return

    test_id = active["id"]
    saved_results = active.get("results") or {}
    test = saved_results.get("test") or test or {}
    saved_progress = saved_results.get("progress") or {}
    for short, section in (("l", "listening"), ("r", "reading"), ("w", "writing"), ("s", "speaking")):
        if short in saved_progress:
            st.session_state.setdefault(f"mock_{short}_result_{test_id}", saved_progress[short])
    st.session_state.setdefault(f"mock_timers_{test_id}", saved_progress.get("timers", {}))
    listening = test.get("listening", {})
    reading = test.get("reading", {})
    if not listening or not reading:
        st.error("The saved mock test is incomplete. Start a new mock after resolving this record.")
        return
    st.info("Timed mode: start each section timer when you are ready. Deadlines are saved with your mock and continue after refresh.")
    st.subheader("Section 1 — Listening")
    _render_mock_section_timer(client, uid, test_id, test, "listening", "Listening", 15)
    st.write(f"**{listening.get('title', 'Listening')}**")
    audio_key = f"mock_audio_{test_id}"
    if audio_key not in st.session_state:
        try:
            st.session_state[audio_key] = synthesize_listening_audio(listening["script"])
        except Exception as exc:
            st.warning(f"Audio could not be prepared. You can retry by refreshing: {type(exc).__name__}.")
    if st.session_state.get(audio_key):
        st.audio(st.session_state[audio_key], format="audio/mp3")
    st.caption("The listening transcript and answer key remain hidden until the test is completed.")
    with st.form(f"mock_listening_form_{test_id}"):
        l_answers = []
        for i, q in enumerate(listening["questions"]):
            st.markdown(f"**{i+1}. {q['question']}**")
            l_answers.append(st.radio("Select one answer", q["options"], index=None,
                                      key=f"mock_l_{test_id}_{i}", label_visibility="collapsed"))
        l_submit = st.form_submit_button("Submit Listening section")
    if l_submit:
        if _mock_section_expired(test_id, "listening"):
            st.error("Listening time has expired. This section was not submitted.")
        else:
            try:
                _save_mock_section(client, uid, test_id, test, "listening", _score_mock_questions(listening["questions"], l_answers))
                st.success("Listening answers recorded for this mock.")
            except Exception as exc:
                st.error(str(exc))

    st.divider()
    st.subheader("Section 2 — Academic Reading")
    _render_mock_section_timer(client, uid, test_id, test, "reading", "Reading", 20)
    st.markdown(f"**{reading.get('title', 'Reading passage')}**")
    with st.expander("Open reading passage", expanded=True):
        st.write(reading.get("passage", ""))
    with st.form(f"mock_reading_form_{test_id}"):
        r_answers = []
        for i, q in enumerate(reading["questions"]):
            st.markdown(f"**{i+1}. {q['question']}**")
            r_answers.append(st.radio("Select one answer", q["options"], index=None,
                                      key=f"mock_r_{test_id}_{i}", label_visibility="collapsed"))
        r_submit = st.form_submit_button("Submit Reading section")
    if r_submit:
        if _mock_section_expired(test_id, "reading"):
            st.error("Reading time has expired. This section was not submitted.")
        else:
            try:
                _save_mock_section(client, uid, test_id, test, "reading", _score_mock_questions(reading["questions"], r_answers))
                st.success("Reading answers recorded for this mock.")
            except Exception as exc:
                st.error(str(exc))

    st.divider()
    st.subheader("Section 3 — Academic Writing")
    _render_mock_section_timer(client, uid, test_id, test, "writing", "Writing", 40)
    writing = test.get("writing", {})
    st.write(writing.get("prompt", ""))
    st.caption("Scaled practice time: 40 minutes · Minimum: 250 words.")
    with st.form(f"mock_writing_form_{test_id}"):
        writing_text = st.text_area("Your Task 2 essay", height=260, key=f"mock_w_text_{test_id}")
        writing_submit = st.form_submit_button("Submit Writing section for AI review")
    if writing_submit:
        if _mock_section_expired(test_id, "writing"):
            st.error("Writing time has expired. This section was not submitted.")
        elif len(writing_text.split()) < 30:
            st.warning("Write at least 30 words so the tutor can review your response.")
        elif not settings.groq_ready:
            st.error("Groq is not configured.")
        else:
            with st.spinner("Reviewing your essay against the four IELTS criteria..."):
                try:
                    from src.academic import review_academic_writing
                    feedback = review_academic_writing(settings.groq_api_key, settings.groq_model,
                        "task_2", writing.get("prompt", ""), writing_text,
                        profile.get("preferred_explanation_language") or "English")
                    _save_mock_section(client, uid, test_id, test, "writing", {
                        "word_count": len(writing_text.split()), "response_text": writing_text,
                        "feedback": feedback})
                    st.success("Writing feedback saved for this mock session.")
                except Exception as exc:
                    st.error(f"Writing review failed: {type(exc).__name__}: {exc}")
    if st.session_state.get(f"mock_w_result_{test_id}"):
        wr = st.session_state[f"mock_w_result_{test_id}"]
        st.write(wr["feedback"].get("overall_guidance", ""))
        st.caption(f"{wr['word_count']} words · AI feedback is formative, not an official score.")

    st.divider()
    st.subheader("Section 4 — Speaking")
    _render_mock_section_timer(client, uid, test_id, test, "speaking", "Speaking", 3)
    speaking = test.get("speaking", {})
    st.write(speaking.get("prompt", ""))
    st.caption("Scaled practice time: 3 minutes, including preparation and response.")
    recording = st.audio_input("Record your mock Speaking answer", key=f"mock_s_audio_{test_id}")
    if recording and st.button("Transcribe and review mock Speaking", key=f"mock_s_submit_{test_id}"):
        if _mock_section_expired(test_id, "speaking"):
            st.error("Speaking time has expired. This section was not submitted.")
        else:
            with st.spinner("Transcribing and reviewing your spoken response..."):
                try:
                    transcript = transcribe_audio(settings.groq_api_key, settings.groq_stt_model,
                        recording.getvalue(), "mock_speaking.wav", recording.type or "audio/wav")
                    feedback = review_speaking_transcript(settings.groq_api_key, settings.groq_model,
                        speaking.get("prompt", ""), transcript, 2)
                    _save_mock_section(client, uid, test_id, test, "speaking", {"transcript": transcript, "feedback": feedback})
                    st.success("Speaking feedback saved for this mock session.")
                except Exception as exc:
                    st.error(f"Speaking review failed: {type(exc).__name__}: {exc}")
    sr = st.session_state.get(f"mock_s_result_{test_id}")
    if sr:
        st.markdown("**Transcript**")
        st.write(sr["transcript"])
        st.write(sr["feedback"].get("sample_upgrade", ""))

    st.divider()
    l_result = st.session_state.get(f"mock_l_result_{test_id}")
    r_result = st.session_state.get(f"mock_r_result_{test_id}")
    w_result = st.session_state.get(f"mock_w_result_{test_id}")
    s_result = st.session_state.get(f"mock_s_result_{test_id}")
    complete = all([l_result, r_result, w_result, s_result])
    if complete:
        objective = round((l_result["percentage"] + r_result["percentage"]) / 2, 1)
        if st.button("Complete mock test and save final report", type="primary", key=f"mock_finish_{test_id}"):
            final = {
                "objective_percentage": objective,
                "listening": l_result, "reading": r_result,
                "writing": w_result, "speaking": s_result,
                "disclaimer": "Practice-only results. Objective percentage is not an IELTS band score; AI Writing/Speaking feedback is not an official examiner assessment.",
            }
            try:
                complete_mock_record(client, uid, test_id, final)
                for skill, result in [("listening", l_result), ("reading", r_result)]:
                    client.table("skill_scores").insert({
                        "user_id": uid, "skill": skill, "score": result["percentage"],
                        "score_type": "mock_practice_percentage",
                    }).execute()
                st.success("Your completed four-skill mock and final report have been saved.")
                st.session_state[f"mock_completed_{test_id}"] = final
            except Exception as exc:
                st.error(f"Mock report could not be saved: {type(exc).__name__}: {exc}")
    elif any([l_result, r_result, w_result, s_result]):
        st.info("Your submitted sections are retained in this browser session. Complete all four sections to save the final mock report.")
    finished = st.session_state.get(f"mock_completed_{test_id}")
    if finished:
        st.metric("Objective section average", f"{finished['objective_percentage']}%")
        st.write("Listening and Reading are automatically scored. Writing and Speaking are reported through qualitative AI feedback only.")
        st.caption(finished["disclaimer"])


def _render_exam_date_planner(client, user, profile) -> None:
    """Let the learner save an exam date and view a practical weekly plan."""
    st.divider()
    st.header("🗓️ IELTS Exam-Date Study Planner")
    st.caption("Create a realistic seven-day plan and preparation milestones based on your test date and daily study goal.")
    user_id = str(user.id)
    try:
        saved = get_saved_exam_schedule(client, user_id)
    except Exception:
        saved = None
        st.warning("Your saved study schedule could not be loaded. You can try creating a new one.")

    saved_data = (saved or {}).get("activity_data") or {}
    default_exam_date = date.today() + timedelta(days=90)
    try:
        if saved_data.get("exam_date"):
            parsed = date.fromisoformat(saved_data["exam_date"])
            if date.today() < parsed <= date.today() + timedelta(days=365):
                default_exam_date = parsed
    except (TypeError, ValueError):
        pass

    exam_date = st.date_input(
        "Your planned IELTS test date",
        value=default_exam_date,
        min_value=date.today() + timedelta(days=1),
        max_value=date.today() + timedelta(days=365),
        key="phase12_exam_date",
    )
    daily_goal = int(profile.get("daily_goal_minutes") or 60)
    target_band = float(profile.get("target_band") or 7.0)
    st.caption(f"Plan settings: Band {target_band:.1f} target · {daily_goal} minutes per day")
    if st.button("Create / update my study schedule", type="primary", key="create_exam_schedule"):
        try:
            with st.spinner("Building your exam-date study plan..."):
                schedule = build_exam_schedule(exam_date, daily_goal, target_band)
                save_exam_schedule(client, user_id, schedule)
            st.success("Your IELTS study schedule has been saved.")
            st.rerun()
        except Exception as exc:
            st.error("The study schedule could not be created. Please check the date and try again.")
            st.caption(f"Technical detail: {type(exc).__name__}: {exc}")

    if not saved_data:
        st.info("Choose your expected test date and create your first schedule. You can update it whenever your exam date changes.")
        return

    remaining = saved_data.get("days_remaining")
    c1, c2, c3 = st.columns(3)
    c1.metric("Days until test", remaining if remaining is not None else "—")
    c2.metric("Weeks remaining", saved_data.get("weeks_remaining", "—"))
    c3.metric("Daily study goal", f"{saved_data.get('daily_goal_minutes', daily_goal)} min")
    st.markdown(f"**Planned test date:** {saved_data.get('exam_date', 'Not available')}")
    if int(remaining or 0) <= 14:
        st.warning("Your test date is close. Prioritise timed practice, review recurring errors and avoid starting too many new topics.")

    existing_completed = {
        task_key(day, activity)
        for day in saved_data.get("weekly_schedule", [])
        for activity in day.get("activities", [])
        if activity.get("completed")
    }
    progress = apply_schedule_progress(saved_data, existing_completed)["progress"]
    st.markdown("### Your study progress")
    p1, p2, p3 = st.columns(3)
    p1.metric("Tasks completed", f"{progress['completed_tasks']} / {progress['total_tasks']}")
    p2.metric("Study minutes completed", f"{progress['completed_minutes']} / {progress['total_minutes']}")
    p3.metric("Schedule completion", f"{progress['completion_percent']}%")
    st.progress(progress["completion_percent"] / 100)

    st.markdown("### Daily practice checklist")
    st.caption("Tick the activities you have actually completed, then save your progress. You can update this checklist at any time.")
    selected_tasks = set()
    with st.form(f"phase13_progress_form_{saved.get('id', 'schedule')}"):
        for day in saved_data.get("weekly_schedule", []):
            day_title = f"{day.get('date', '')} · Focus: {day.get('focus_skill', 'All skills')}"
            with st.expander(day_title):
                for activity in day.get("activities", []):
                    key = task_key(day, activity)
                    label = f"{activity.get('skill', 'Skill')} — {activity.get('minutes', 0)} min: {activity.get('task', 'Complete focused practice.')}"
                    if st.checkbox(
                        label,
                        value=bool(activity.get("completed", False)),
                        key=f"phase13_{saved.get('id')}_{day.get('date')}_{activity.get('skill')}",
                    ):
                        selected_tasks.add(key)
        submitted = st.form_submit_button("Save my practice progress", type="primary")
    if submitted:
        try:
            save_schedule_progress(client, user_id, str(saved["id"]), saved_data, selected_tasks)
            st.success("Your practice progress has been saved.")
            st.rerun()
        except Exception as exc:
            st.error("Your practice progress could not be saved. Please try again.")
            st.caption(f"Technical detail: {type(exc).__name__}: {exc}")

    st.markdown("### Your next seven days")
    for day in saved_data.get("weekly_schedule", []):
        with st.expander(f"{day.get('date', '')} · Focus: {day.get('focus_skill', 'All skills')} · {day.get('total_minutes', 0)} minutes"):
            for activity in day.get("activities", []):
                status = "Completed" if activity.get("completed") else "Not completed"
                st.markdown(f"**{activity.get('skill', 'Skill')} — {activity.get('minutes', 0)} min · {status}**")
                st.write(activity.get("task", "Complete focused practice and review your mistakes."))
    st.markdown("### Preparation milestones")
    for milestone in saved_data.get("milestones", []):
        st.markdown(f"**{milestone.get('date', '')} · {milestone.get('title', 'Milestone')}**")
        st.write(milestone.get("description", "Review your progress."))
    st.caption(saved_data.get("disclaimer", "Practice guidance only; not an official IELTS score or prediction."))



def _render_error_review(client, user) -> None:
    """Help the learner actively correct saved language mistakes."""
    st.divider()
    st.header("🧠 IELTS Mistake Review & Mastery")
    st.write(
        "Revisit mistakes from your Grammar & Sentence Coach. Try correcting each "
        "sentence before revealing the saved correction, then schedule your next review."
    )
    try:
        items = get_error_review_items(client, str(user.id), limit=150)
    except Exception as exc:
        st.error(f"Could not load your mistake review: {type(exc).__name__}: {exc}")
        return

    due_items = [item for item in items if item.get("is_due")]
    scheduled_items = [item for item in items if not item.get("is_due")]
    metric_cols = st.columns(3)
    metric_cols[0].metric("Saved mistakes", len(items))
    metric_cols[1].metric("Due to review", len(due_items))
    metric_cols[2].metric("Scheduled for later", len(scheduled_items))

    if not items:
        st.info("Your mistake notebook is empty. Submit a few sentences in Grammar & Writing Feedback to build your review list.")
        return
    if not due_items:
        st.success("You are up to date. Your saved mistakes already have a future review date.")
    else:
        st.markdown(f"### Review queue · {len(due_items)} due")
        st.caption("First attempt the correction yourself. Use the reveal section only after you have tried.")
        for index, item in enumerate(due_items[:20], start=1):
            item_id = str(item.get("id", index))
            category = item.get("error_category") or "Language"
            with st.container(border=True):
                st.markdown(f"**{index}. {category}** · {item.get('skill', 'Writing').title()}")
                st.markdown("**Your original text**")
                st.write(item.get("original_text") or "No original text was saved.")
                with st.expander("Reveal correction and explanation"):
                    st.markdown("**Suggested correction**")
                    st.success(item.get("corrected_text") or "No correction was saved.")
                    if item.get("explanation"):
                        st.write(item["explanation"])
                st.caption("How confidently can you correct this now?")
                rating_cols = st.columns(4)
                ratings = [("Again", "Review tomorrow"), ("Hard", "In 2 days"),
                           ("Good", "In 4 days"), ("Easy", "In 7 days")]
                for col, (rating, hint) in zip(rating_cols, ratings):
                    with col:
                        if st.button(rating, key=f"mistake_{item_id}_{rating}", help=hint,
                                     use_container_width=True):
                            try:
                                scheduled = schedule_error_review(
                                    client, str(user.id), item_id, rating
                                )
                                st.success(
                                    f"Saved. This mistake is scheduled for "
                                    f"{scheduled.get('next_review_at', '')[:10]}."
                                )
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Could not save review: {type(exc).__name__}: {exc}")
    if scheduled_items:
        with st.expander(f"Upcoming mistake reviews ({len(scheduled_items)})"):
            for item in scheduled_items[:30]:
                st.write(
                    f"**{item.get('error_category', 'Language')}** · "
                    f"{(item.get('next_review_at') or '')[:10]} — "
                    f"{(item.get('original_text') or '')[:180]}"
                )



def _render_adaptive_recovery(client, user, profile) -> None:
    """Show a daily practice split driven by recent saved learner evidence."""
    st.divider()
    st.header("🎯 Adaptive Learning & Weak-Skill Recovery")
    st.write(
        "Your practice priorities are recalculated from your recent percentage-based "
        "Listening/Reading attempts and recurring language errors. Missing evidence is "
        "shown as a baseline need, not a zero score."
    )
    goal = int(profile.get("daily_goal_minutes") or 60)
    try:
        plan = get_adaptive_recovery_plan(client, str(user.id), goal)
    except Exception as exc:
        st.error(f"Could not build your adaptive recovery plan: {type(exc).__name__}: {exc}")
        return

    priority_names = {
        "high priority": "High priority",
        "developing": "Needs development",
        "insufficient evidence": "Baseline needed",
        "maintenance": "Maintain",
    }
    first = plan["priority_order"][0]
    st.caption(
        f"Daily target: {plan['daily_goal_minutes']} minutes · "
        f"Analysis window: last {plan['window_days']} days"
    )
    st.info(
        f"**First focus: {first.title()}** — "
        f"{plan['skills'][first]['reason']}"
    )
    columns = st.columns(4)
    for column, skill in zip(columns, ("listening", "reading", "writing", "speaking")):
        item = plan["skills"][skill]
        with column:
            st.metric(skill.title(), f"{item['recommended_minutes']} min")
            st.caption(priority_names[item["priority"]])
            if item["latest_percentage"] is not None:
                st.caption(f"Latest: {item['latest_percentage']:.1f}% · "
                           f"Average: {item['average_percentage']:.1f}%")
            else:
                st.caption(f"Attempts: {item['attempts_45_days']} · "
                           "No comparable percentage score")
            if item["top_error_categories"]:
                st.caption("Recurring: " + ", ".join(item["top_error_categories"]))

    st.markdown("### Your focused recovery tasks")
    for rank, skill in enumerate(plan["priority_order"], start=1):
        item = plan["skills"][skill]
        with st.expander(
            f"{rank}. {skill.title()} · {item['recommended_minutes']} minutes · "
            f"{priority_names[item['priority']]}",
            expanded=rank == 1,
        ):
            st.write(item["reason"])
            st.write(item["practice_task"])
            if item["top_error_categories"]:
                st.write("Review these recurring areas: " + ", ".join(item["top_error_categories"]))
            if item["latest_percentage"] is None:
                st.caption("Complete a practice attempt to establish a comparable baseline.")
    st.caption(plan["disclaimer"])


def _render_phase19_revision_center(client, user, profile) -> None:
    """Display due revision prompts and a seven-day learner activity summary."""
    st.divider()
    st.header("🔔 Phase 19 — Personalised Revision & Study Insights")
    st.caption("Your reminders are shown inside this dashboard using your saved practice records. No email or push notifications are sent.")
    daily_goal = int(profile.get("daily_goal_minutes") or 60)
    try:
        data = load_phase19_data(client, str(user.id), daily_goal)
        revision = build_revision_plan(
            data["errors"], data["vocabulary"], data["recovery"],
            [item for item in data["mocks"] if item.get("status") == "in_progress"],
            daily_goal,
        )
        insights = build_weekly_insights(
            data["scores"], data["activities"], data["writing"],
            data["speaking"], data["mocks"],
        )
    except Exception as exc:
        st.warning("Your revision reminders and weekly insights could not be loaded. Your other IELTS tools remain available.")
        st.caption(f"Technical detail: {type(exc).__name__}")
        return

    reminder_cols = st.columns(3)
    reminder_cols[0].metric("Mistakes due", revision["due_mistakes"])
    reminder_cols[1].metric("Vocabulary due", revision["due_vocabulary"])
    reminder_cols[2].metric("Unfinished mocks", revision["unfinished_mocks"])

    st.markdown("### Today's revision plan")
    st.caption(f"Suggested focus: {revision.get('focus_skill').title() if revision.get('focus_skill') else 'Build practice evidence'} · {revision['planned_minutes']} of {revision['daily_goal_minutes']} minutes")
    for index, task in enumerate(revision["tasks"], start=1):
        with st.container(border=True):
            st.markdown(f"**{index}. {task['title']}** · {task['minutes']} min")
            st.write(task["detail"])
            if task.get("count", 0) > 1:
                st.caption(f"{task['count']} items currently available")
    if revision["reminders"]:
        with st.expander(f"Your reminders ({len(revision['reminders'])})", expanded=True):
            for item in revision["reminders"]:
                priority = "⚠️" if item["priority"] == "High" else "•"
                st.markdown(f"{priority} **{item['type']}: {item['title']}**")
                st.caption(item["detail"])
    else:
        st.success("No overdue revision items were found. Keep your routine consistent.")

    st.markdown("### Your last seven days")
    metrics = st.columns(4)
    metrics[0].metric("Recorded study minutes", insights["study_minutes"])
    metrics[1].metric("Active study days", f"{insights['active_days']}/7")
    metrics[2].metric("Writing submissions", insights["writing_submissions"])
    metrics[3].metric("Speaking sessions", insights["speaking_sessions"])
    if insights["score_attempt_change"] is not None:
        st.caption(f"Objective practice attempts: {insights['score_attempts']} this week, compared with {insights['previous_week_score_attempts']} last week ({insights['score_attempt_change']:+}).")
    else:
        st.caption(f"Objective practice attempts recorded this week: {insights['score_attempts']}. A previous-week comparison will appear after another week of saved results.")
    skill_rows = [
        {
            "Skill": skill.title(),
            "Saved attempts": item["recorded_attempts"],
            "Practice average": f"{item['practice_average']}%" if item["practice_average"] is not None else "Not enough comparable scores",
        }
        for skill, item in insights["skill_evidence"].items()
    ]
    st.dataframe(skill_rows, use_container_width=True, hide_index=True)
    if insights["skills_needing_evidence"]:
        st.info("Build more saved practice evidence for: " + ", ".join(x.title() for x in insights["skills_needing_evidence"]) + ".")
    st.write(insights["insight"])
    st.caption(revision["disclaimer"] + " " + insights["disclaimer"])


def _render_phase20_readiness_panel(settings, profile) -> None:
    """Show deployment configuration checks without revealing secret values."""
    with st.expander("🛡️ Final app readiness & security checklist", expanded=False):
        try:
            crew_status = crewai_runtime_status()
            report = build_readiness_report(
                settings, profile, crew_status.get("python_version", "unknown"),
                bool(crew_status.get("available")),
            )
        except Exception:
            st.warning("The readiness report could not be created. Your existing IELTS practice tools remain available.")
            return

        if report["required_ready"]:
            st.success(report["status"])
        else:
            st.warning(report["status"])
        for item in report["checks"]:
            icon = "✅" if item["status"] == "Ready" else ("ℹ️" if item["status"] == "Optional" else "⚠️")
            st.markdown(f"{icon} **{item['name']} — {item['status']}**")
            st.caption(item["detail"])
        st.caption(report["security_note"])
        st.caption(report["scope_note"])


def render_dashboard(client, user, settings) -> None:
    profile = fetch_profile(client, str(user.id)) or {}
    name = profile.get("display_name") or "Learner"
    target = float(profile.get("target_band") or settings.target_band)
    daily_goal = int(profile.get("daily_goal_minutes") or settings.daily_goal_minutes)
    st.markdown(
        f'<div class="hero"><h1>Welcome back, {name} 👋</h1>'
        f'<p>Your IELTS Academic preparation, organized around your goal of Band {target:.1f}.</p></div>',
        unsafe_allow_html=True,
    )
    st.subheader("Your study overview")
    cols = st.columns(4)
    for col, label, value, hint in zip(
        cols,
        ["Target band", "Daily study goal", "Skills in training", "Learning status"],
        [f"{target:.1f}", f"{daily_goal} min", "4", "Learning engine ready"],
        ["Your preparation target", "Planned focused learning", "Listening · Reading · Writing · Speaking", "Generate your first AI lesson below"],
    ):
        col.metric(label, value, help=hint)
    left, right = st.columns([1.45, 1])
    with left:
        st.markdown("### Four IELTS skills")
        for skill in ["Listening", "Reading", "Writing", "Speaking"]:
            st.markdown(f"**{skill}**")
            st.progress(0, text="Assessment not yet recorded")
    with right:
        st.markdown("### Your daily goal")
        fig = go.Figure(go.Pie(
            labels=["Available to plan", "Completed"], values=[daily_goal, 0],
            hole=0.76, textinfo="none", marker={"colors": ["#DBEAFE", "#2563EB"]},
            showlegend=False,
        ))
        fig.update_layout(height=210, margin={"l": 0, "r": 0, "t": 4, "b": 0},
            annotations=[{"text": f"{daily_goal}<br><sup>minutes</sup>", "showarrow": False, "font": {"size": 22}}])
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption("Your study plan is saved to your personal learning history.")

    _render_phase19_revision_center(client, user, profile)
    _render_exam_date_planner(client, user, profile)
    _render_adaptive_recovery(client, user, profile)
    _render_error_review(client, user)
    render_learning_center(client, user, settings, profile)
    render_agent_studio(client, user, settings, profile)
    render_vocabulary_lab(client, user, settings, profile)
    render_learning_analytics(client, user)
    render_mock_test_centre(client, user, settings, profile)

    st.divider()
    st.header("📖 Reading & Writing Labs")
    reading_tab, writing_tab = st.tabs(["Academic Reading", "Academic Writing"])
    with reading_tab:
        _render_reading(client, user, settings)
    with writing_tab:
        _render_writing(client, user, settings, profile)

    st.divider()
    st.header("🎧 Listening & Speaking Labs")
    listening_tab, speaking_tab = st.tabs(["Listening practice", "Speaking practice"])
    with listening_tab:
        _render_listening(client, user, settings)
    with speaking_tab:
        _render_speaking(client, user, settings)

    st.divider()
    st.subheader("🤖 AI model connection")
    st.caption(f"Selected Groq model: {settings.groq_model}")
    if not settings.groq_ready:
        st.warning("Groq API key is not configured yet. Add GROQ_API_KEY in Streamlit Cloud → App settings → Secrets.")
    elif st.button("Test Groq AI connection"):
        with st.spinner("Connecting to Groq and testing the IELTS tutor..."):
            try:
                reply = test_groq_connection(settings.groq_api_key, settings.groq_model)
                st.success("Groq connection successful. Your selected model responded.")
                st.markdown("**Test response:**")
                st.write(reply)
            except Exception as exc:
                st.error("Groq connection test failed. Check the API key, model access, and Streamlit logs.")
                st.caption(f"Technical detail: {type(exc).__name__}: {exc}")
    st.caption("AI feedback is for practice and is not an official IELTS score.")
    _render_phase20_readiness_panel(settings, profile)
