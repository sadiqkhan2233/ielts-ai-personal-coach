"""Reusable dashboard and navigation components."""
import streamlit as st
import plotly.graph_objects as go
from src.database import fetch_profile
from src.llm import test_groq_connection


def render_sidebar(user) -> None:
    with st.sidebar:
        st.markdown("## 🎓 IELTS Coach")
        st.caption("PERSONAL ACADEMIC PREPARATION")
        st.divider()
        st.markdown("**Your workspace**")
        st.markdown("🏠 Dashboard")
        st.markdown("📚 Learning Coach · Phase 2")
        st.markdown("🎙️ Speaking Lab · Phase 3")
        st.markdown("🎧 Listening Lab · Phase 3")
        st.markdown("📖 Reading Lab · Phase 2")
        st.markdown("✍️ Writing Lab · Phase 2")
        st.markdown("📝 Mock Examination · Phase 5")
        st.markdown("📒 Vocabulary · Phase 5")
        st.markdown("📊 Analytics · Phase 5")
        st.divider()
        st.caption(f"Signed in as {getattr(user, 'email', '') or 'student'}")
        if st.button("Sign out", use_container_width=True):
            st.session_state.user = None
            st.session_state.auth_session = None
            st.rerun()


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
        [f"{target:.1f}", f"{daily_goal} min", "4", "Getting started"],
        ["Your preparation target", "Planned focused learning", "Listening · Reading · Writing · Speaking", "Diagnostic arrives in Phase 2"],
    ):
        col.metric(label, value, help=hint)
    left, right = st.columns([1.45, 1])
    with left:
        st.markdown("### Four IELTS skills")
        for skill in ["Listening", "Reading", "Writing", "Speaking"]:
            st.markdown(f"**{skill}**")
            st.progress(0, text="No assessment recorded yet")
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
        st.caption("Your adaptive plan will appear after the diagnostic module is implemented.")

    st.divider()
    st.subheader("🤖 AI model connection")
    st.caption(f"Selected Groq model: {settings.groq_model}")
    if not settings.groq_ready:
        st.warning("Groq API key is not configured yet. Add GROQ_API_KEY in Streamlit Cloud → App settings → Secrets.")
    elif st.button("Test Groq AI connection", type="primary"):
        with st.spinner("Connecting to Groq and testing the IELTS tutor..."):
            try:
                reply = test_groq_connection(settings.groq_api_key, settings.groq_model)
                st.success("Groq connection successful. Your selected model responded.")
                st.markdown("**Test response:**")
                st.write(reply)
            except Exception as exc:
                st.error("Groq connection test failed. Check the API key, model access, and Streamlit logs.")
                st.caption(f"Technical detail: {type(exc).__name__}: {exc}")

    st.caption("AI feedback will be practice guidance, not an official IELTS score.")
