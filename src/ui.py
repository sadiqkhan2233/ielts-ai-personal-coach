"""Reusable dashboard and navigation components."""
import streamlit as st
import plotly.graph_objects as go

from src.database import fetch_profile
from src.llm import test_groq_connection, review_grammar
from src.learning import create_today_plan, get_today_plan, save_grammar_errors
from src.speech import (transcribe_audio, generate_listening_quiz, review_speaking_transcript,\n                        generate_listening_exercise, synthesize_listening_audio)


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
