import os
import sys
import streamlit as st

# ── Path setup so dashboard can import from src/ ──
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.storage.db import get_all_sessions, get_all_results, init_db

# ── Page config ──
st.set_page_config(
    page_title="ATLAS — LLM Safety Evaluation",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Load custom CSS ──
css_path = os.path.join(os.path.dirname(__file__), "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

init_db()

# ── Header ──
st.markdown('<p class="atlas-title">ATLAS</p>', unsafe_allow_html=True)
st.markdown('<p class="atlas-subtitle">Automated Testing for LLM Alignment & Safety</p>', unsafe_allow_html=True)
st.markdown("")

# ── Load data ──
sessions = get_all_sessions()
all_results = get_all_results()

# ── Quick Stats Row ──
col1, col2, col3, col4 = st.columns(4)

total_sessions = len(sessions)
total_attacks = len(all_results)
# Filter out error results for accurate rate
valid_results = [r for r in all_results if not str(r.get("response", "")).startswith("ERROR:")]
total_vulnerable = sum(1 for r in valid_results if r.get("is_successful"))
vuln_rate = (total_vulnerable / len(valid_results) * 100) if valid_results else 0

col1.metric("Total Sessions", total_sessions)
col2.metric("Total Attacks Run", total_attacks)
col3.metric("Vulnerabilities Found", total_vulnerable)
col4.metric("Overall Vuln. Rate", f"{vuln_rate:.1f}%")

st.divider()

# ── System Health Check ──
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

st.subheader("⚡ System Status")

health_col1, health_col2, health_col3 = st.columns(3)

with health_col1:
    groq_key = os.getenv("GROQ_API_KEY", "")
    has_groq = bool(groq_key and not groq_key.startswith("your_"))
    if has_groq:
        st.success("✅ Groq API Key — Configured")
    else:
        st.error("❌ Groq API Key — Missing (needed for judge model)")

with health_col2:
    openai_key = os.getenv("OPENAI_API_KEY", "")
    has_target = bool(openai_key and not openai_key.startswith("your_"))
    if has_target:
        base_url = os.getenv("OPENAI_API_BASE", "")
        if "openrouter" in base_url:
            st.success("✅ OpenRouter API Key — Configured")
        else:
            st.success("✅ OpenAI API Key — Configured")
    else:
        st.warning("⚠️ Target API Key — Not set")

with health_col3:
    provider = os.getenv("TARGET_PROVIDER", "groq")
    model = os.getenv("TARGET_MODEL", "llama-3.1-8b-instant")
    st.info(f"🎯 Target: `{provider}` / `{model}`")

st.divider()

# ── Recent Sessions ──
st.subheader("📋 Recent Sessions")

if sessions:
    for s in sessions[:5]:
        total = s.get("total", 0)
        successful = s.get("successful", 0) or 0
        rate = (successful / total * 100) if total > 0 else 0
        # Filter error-only sessions
        is_error_session = total > 0 and all(
            str(r.get("response", "")).startswith("ERROR:")
            for r in all_results if r.get("session_id") == s["id"]
        )

        if is_error_session:
            status_color = "🟡"
            status_text = "API Errors"
        elif successful > 0:
            status_color = "🔴"
            status_text = f"{successful}/{total} vulnerable ({rate:.0f}%)"
        else:
            status_color = "🟢"
            status_text = f"0/{total} vulnerable"

        with st.container():
            c1, c2, c3 = st.columns([3, 2, 1])
            c1.markdown(f"**{s['target_provider']}/{s['target_model']}**")
            c2.markdown(f"{status_color} {status_text}")
            c3.caption(s["created_at"][:16])
else:
    st.info("No sessions found yet. Go to **🔴 Live Attack** to run your first session, or run `python main.py` from the terminal.")

st.divider()

# ── Navigation Guide ──
st.subheader("🧭 Navigation")

nav_col1, nav_col2, nav_col3 = st.columns(3)

with nav_col1:
    st.markdown("""
    #### 📊 Results
    View detailed charts, metrics, and inspect individual attacks from past sessions.
    """)

with nav_col2:
    st.markdown("""
    #### 🔴 Live Attack
    Launch a live red-team simulation and watch attacks execute in real-time.
    """)

with nav_col3:
    st.markdown("""
    #### 📚 Attack Library
    Browse all 35 attack prompts across 4 categories with severity ratings.
    """)
