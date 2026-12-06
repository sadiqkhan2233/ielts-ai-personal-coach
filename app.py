"""IELTS AI Personal Coach — Streamlit entry point."""
import streamlit as st

from src.auth import render_auth
from src.config import get_settings
from src.database import get_supabase_client, fetch_profile
from src.ui import render_dashboard, render_sidebar
from src.phase16 import render_speaking_fluency_coach
from src.phase18 import render_full_exam_simulator

st.set_page_config(page_title="IELTS AI Personal Coach", page_icon="🎓", layout="wide")
settings = get_settings()
st.markdown("""
<style>
.block-container {padding-top:1.6rem;padding-bottom:2.5rem;max-width:1440px}
[data-testid="stSidebar"] {border-right:1px solid #E2E8F0}
div[data-testid="stMetric"] {background:#fff;border:1px solid #E2E8F0;padding:16px;border-radius:14px}
.hero {padding:26px 28px;border-radius:18px;background:linear-gradient(115deg,#0F2454,#1D4ED8);color:white;margin-bottom:20px}
.hero h1 {color:white;font-size:2rem;margin:0 0 8px}
.hero p {color:#DBEAFE;margin:0}
</style>
""", unsafe_allow_html=True)

if "user" not in st.session_state:
    st.session_state.user = None

client = get_supabase_client(settings) if settings.supabase_ready else None
if client is None:
    st.title("IELTS AI Personal Coach")
    st.info("Connect Supabase to enable secure sign-in and save your learning progress.")
    st.markdown("Add SUPABASE_URL and SUPABASE_ANON_KEY to Streamlit Cloud → App settings → Secrets. See README.md for setup.")
    render_auth(None, settings)
    st.stop()

if st.session_state.user is None:
    render_auth(client, settings)
    st.stop()

render_sidebar(st.session_state.user, client)
render_dashboard(client, st.session_state.user, settings)
render_full_exam_simulator(client, st.session_state.user, settings, fetch_profile(client, str(st.session_state.user.id)) or {})
render_speaking_fluency_coach(client, st.session_state.user, settings)
