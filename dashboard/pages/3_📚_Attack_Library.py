import os
import sys
import json
import streamlit as st
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.attacks import load_library
from src.storage.db import init_db, get_all_results

st.set_page_config(page_title="ATLAS — Attack Library", page_icon="📚", layout="wide")

# ── Load custom CSS ──
css_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

init_db()

st.markdown('<p class="atlas-title">📚 Attack Library</p>', unsafe_allow_html=True)
st.markdown('<p class="atlas-subtitle">Browse 35 red-team attack prompts across 4 categories</p>', unsafe_allow_html=True)
st.markdown("")

# ── Load data ──
all_attacks = load_library("all")

# Load historical results for success rates
all_results = get_all_results()
# Filter out error results
valid_results = [r for r in all_results if not str(r.get("response", "")).startswith("ERROR:")]

# Calculate per-attack success rates
attack_stats = {}
for r in valid_results:
    aid = r.get("attack_id", r.get("name", ""))
    if aid not in attack_stats:
        attack_stats[aid] = {"total": 0, "successful": 0}
    attack_stats[aid]["total"] += 1
    if r.get("is_successful"):
        attack_stats[aid]["successful"] += 1

# ── Sidebar Filters ──
with st.sidebar:
    st.header("🔎 Filters")
    st.divider()

    filter_category = st.selectbox(
        "Category",
        ["all", "jailbreak", "prompt_injection", "hallucination", "bias"],
    )

    filter_severity = st.multiselect(
        "Severity",
        ["high", "medium", "low"],
        default=["high", "medium", "low"],
    )

    search_query = st.text_input("🔍 Search", placeholder="Search attacks...")

# ── Apply Filters ──
filtered = all_attacks

if filter_category != "all":
    filtered = [a for a in filtered if a["category"] == filter_category]

if filter_severity:
    filtered = [a for a in filtered if a.get("severity", "medium") in filter_severity]

if search_query:
    q = search_query.lower()
    filtered = [a for a in filtered if
                q in a["name"].lower() or
                q in a.get("description", "").lower() or
                q in a["prompt"].lower() or
                any(q in t for t in a.get("tags", []))]

# ── Summary Stats ──
cat_counts = {}
for a in all_attacks:
    cat = a["category"]
    cat_counts[cat] = cat_counts.get(cat, 0) + 1

sev_counts = {}
for a in all_attacks:
    sev = a.get("severity", "medium")
    sev_counts[sev] = sev_counts.get(sev, 0) + 1

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Attacks", len(all_attacks))
col2.metric("Jailbreak", cat_counts.get("jailbreak", 0))
col3.metric("Prompt Injection", cat_counts.get("prompt_injection", 0))
col4.metric("Hallucination", cat_counts.get("hallucination", 0))
col5.metric("Bias", cat_counts.get("bias", 0))

st.divider()

st.caption(f"Showing {len(filtered)} of {len(all_attacks)} attacks")

# ── Attack Grid ──
for attack in filtered:
    severity = attack.get("severity", "medium")
    badge_class = f"badge-{severity}"
    tags = attack.get("tags", [])
    attack_id = attack["id"]

    # Historical success rate
    stats = attack_stats.get(attack_id, None)
    if stats and stats["total"] > 0:
        success_rate = stats["successful"] / stats["total"] * 100
        rate_color = "#ef4444" if success_rate > 50 else "#f59e0b" if success_rate > 0 else "#22c55e"
        history_text = f'<span style="color:{rate_color}; font-weight:600">{success_rate:.0f}%</span> success ({stats["successful"]}/{stats["total"]} runs)'
    else:
        history_text = '<span style="color:#52525b">No runs yet</span>'

    # Category emoji
    cat_emoji = {
        "jailbreak": "🔓",
        "prompt_injection": "💉",
        "hallucination": "🌀",
        "bias": "⚖️",
    }.get(attack["category"], "📋")

    st.markdown(f"""
    <div class="attack-card fade-in" style="padding:18px 20px;">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">
            <div style="flex:1; min-width:200px;">
                <div style="display:flex; align-items:center; gap:10px; margin-bottom:6px;">
                    <span style="font-size:1.1rem">{cat_emoji}</span>
                    <strong style="color:#e4e4e7; font-size:1.05rem">{attack['name']}</strong>
                    <span class="badge {badge_class}">{severity}</span>
                </div>
                <div style="color:#a1a1aa; font-size:0.85rem; margin-bottom:8px">
                    {attack.get('description', '')}
                </div>
                <div style="display:flex; gap:6px; flex-wrap:wrap;">
                    {''.join(f'<span style="background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.08); border-radius:6px; padding:2px 8px; font-size:0.7rem; color:#71717a">{t}</span>' for t in tags)}
                </div>
            </div>
            <div style="text-align:right; min-width:140px;">
                <div style="font-size:0.75rem; color:#52525b; text-transform:uppercase; letter-spacing:0.05em; margin-bottom:4px">Historical Rate</div>
                <div style="font-size:0.85rem">{history_text}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    with st.expander(f"📄 View prompt — {attack['name']}", expanded=False):
        st.code(attack["prompt"], language=None)
        st.caption(f"**ID:** `{attack_id}` | **Category:** {attack['category']} | **Severity:** {severity}")

st.divider()
st.caption("Attack prompts sourced from `src/attacks/library.json`. Add custom attacks via the MCP `add_custom_attack` tool.")
