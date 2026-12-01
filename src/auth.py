"""Supabase email/password authentication."""
import streamlit as st
from src.database import ensure_profile


def render_auth(client, settings) -> None:
    st.markdown('<div class="hero"><h1>Your personal IELTS study coach</h1><p>Build confidence across Listening, Reading, Writing and Speaking — one focused session at a time.</p></div>', unsafe_allow_html=True)
    if client is None:
        st.warning("Authentication is unavailable until Supabase is configured.")
        return
    login_tab, signup_tab = st.tabs(["Sign in", "Create account"])
    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email address")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
        if submitted:
            if not email.strip() or not password:
                st.error("Enter your email and password.")
            else:
                try:
                    result = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
                    st.session_state.user = result.user
                    st.session_state.auth_session = result.session
                    client.postgrest.auth(result.session.access_token)
                    ensure_profile(client, result.user)
                    st.rerun()
                except Exception:
                    st.error("Sign-in failed. Check your credentials and Supabase Auth settings.")
    with signup_tab:
        with st.form("signup_form"):
            name = st.text_input("Your name")
            email = st.text_input("Email address", key="signup_email")
            password = st.text_input("Create password (at least 8 characters)", type="password")
            submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)
        if submitted:
            if not email.strip() or len(password) < 8:
                st.error("Enter a valid email and a password with at least 8 characters.")
            else:
                try:
                    result = client.auth.sign_up({
                        "email": email.strip(), "password": password,
                        "options": {"data": {"display_name": name.strip()}},
                    })
                    if result.session:
                        st.session_state.user = result.user
                        st.session_state.auth_session = result.session
                        client.postgrest.auth(result.session.access_token)
                        ensure_profile(client, result.user)
                        st.rerun()
                    else:
                        st.success("Account created. Check your email to confirm, then sign in.")
                except Exception:
                    st.error("Account creation failed. Check Supabase Auth settings or whether this email is registered.")
