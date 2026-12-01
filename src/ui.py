"""Reusable dashboard and navigation components."""
import streamlit as st
import plotly.graph_objects as go

from src.database import fetch_profile
from src.llm import test_groq_connection, review_grammar
from src.learning import create_today_plan, get_today_plan, save_grammar_errors


def render_sidebar(user) -> None:
    with st.sidebar:
        st.markdown("## 🎓 IELTS Coach")
        st.caption("PERSONAL ACADEMIC PREPARATION")
        st.divider()
        st.markdown("**Your workspace**")
        st.markdown("🏠 Dashboard")
        st.markdown("📚 Daily Learning Coach")
        st.markdown("✍️ Grammar & Writing Feedback")
        st.markdown("🎙️ Speaking Lab · Coming next")
        st.markdown("🎧 Listening Lab · Coming next")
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
