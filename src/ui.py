"""Reusable dashboard and navigation components."""
import streamlit as st
import plotly.graph_objects as go

from src.database import fetch_profile
from src.llm import test_groq_connection, review_grammar
from src.learning import create_today_plan, get_today_plan, save_grammar_errors
from src.speech import transcribe_audio, generate_listening_quiz, review_speaking_transcript


def render_sidebar(user) -> None:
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
        st.markdown("📖 Reading Lab · Coming next")
        st.markdown("📝 Mock Examination · Roadmap")
        st.markdown("📒 Vocabulary · Roadmap")
        st.markdown("📊 Analytics · Roadmap")
        st.divider()
        st.caption(f"Signed in as {getattr(user, 'email', '') or 'student'}")
        if st.button("Sign out", use_container_width=True):
            st.session_state.user = None
            st.session_state.auth_session = None
            st.rerun()



def _render_listening(client, user, settings):
    st.subheader("🎧 IELTS Listening Practice")
    st.write("Upload an English audio clip. Listen first, then answer five AI-generated comprehension questions.")
    audio = st.file_uploader("Upload audio (MP3, WAV, M4A or WebM)", type=["mp3", "wav", "m4a", "webm", "ogg"], key="listen_upload")
    if audio:
        data = audio.getvalue()
        st.audio(data, format=audio.type or "audio/wav")
        if st.button("Prepare listening quiz", type="primary"):
            with st.spinner("Transcribing audio and preparing questions..."):
                try:
                    transcript = transcribe_audio(settings.groq_api_key, settings.groq_stt_model, data, audio.name, audio.type)
                    st.session_state["listen_transcript"] = transcript
                    st.session_state["listen_quiz"] = generate_listening_quiz(settings.groq_api_key, settings.groq_model, transcript)
                    st.session_state.pop("listen_result", None)
                    st.success("Quiz ready. Your transcript remains hidden until you submit.")
                except Exception as exc:
                    st.error(f"Listening preparation failed: {type(exc).__name__}: {exc}")
    quiz = st.session_state.get("listen_quiz")
    if quiz:
        with st.form("listen_answers"):
            answers = []
            for i, q in enumerate(quiz["questions"]):
                st.markdown(f"**{i + 1}. {q['question']}**")
                answers.append(st.radio("Select an answer", q["options"], index=None, key=f"listen_{i}", label_visibility="collapsed"))
            submitted = st.form_submit_button("Submit answers", type="primary")
        if submitted:
            if any(a is None for a in answers):
                st.warning("Please answer all five questions.")
            else:
                qs = quiz["questions"]
                score = sum(a == q["options"][q["correct_index"]] for a, q in zip(answers, qs))
                result = {"score": score, "max_score": 5, "percentage": score * 20,
                    "details": [{"your_answer": a, "correct_answer": q["options"][q["correct_index"]],
                    "explanation": q["explanation"], "correct": a == q["options"][q["correct_index"]]}
                    for a, q in zip(answers, qs)]}
                st.session_state["listen_result"] = result
                try:
                    client.table("exercise_attempts").insert({"user_id": str(user.id),
                        "submitted_answer": {"answers": answers}, "objective_score": score,
                        "max_score": 5, "feedback": result}).execute()
                    client.table("skill_scores").insert({"user_id": str(user.id), "skill": "listening",
                        "score": score * 20, "score_type": "practice_percentage"}).execute()
                    st.success("Your result was saved.")
                except Exception as exc:
                    st.error(f"Score calculated, but saving failed: {type(exc).__name__}: {exc}")
    result = st.session_state.get("listen_result")
    if result:
        st.metric("Listening result", f"{result['score']}/5", f"{result['percentage']}%")
        for i, detail in enumerate(result["details"], 1):
            with st.expander(f"Question {i} — {'Correct' if detail['correct'] else 'Review'}"):
                st.write(f"Your answer: {detail['your_answer']}")
                st.write(f"Correct answer: {detail['correct_answer']}")
                st.write(detail["explanation"])
        with st.expander("Show audio transcript"):
            st.write(st.session_state.get("listen_transcript", ""))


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

    render_learning_center(client, user, settings, profile)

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
