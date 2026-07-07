import os
import sys
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.storage.db import get_all_sessions, get_all_results, get_session_results, init_db

st.set_page_config(page_title="ATLAS — Results", page_icon="📊", layout="wide")

# ── Load custom CSS ──
css_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

init_db()

st.markdown('<p class="atlas-title">📊 Results Dashboard</p>', unsafe_allow_html=True)
st.markdown('<p class="atlas-subtitle">Session analysis and attack outcome visualization</p>', unsafe_allow_html=True)
st.markdown("")

# ── Auto-refresh toggle ──
auto_refresh = st.sidebar.toggle("🔄 Auto-refresh (5s)", value=False)
if auto_refresh:
    import time
    st.sidebar.caption("Dashboard refreshes every 5 seconds")

sessions = get_all_sessions()
all_results = get_all_results()

if not sessions:
    st.warning("No sessions found. Run `python main.py` or use the **🔴 Live Attack** page to start a session.")
    st.stop()

SEVERITY_WEIGHTS = {"high": 3, "medium": 2, "low": 1}

# ── Sidebar: Session Picker ──
with st.sidebar:
    st.header("Sessions")
    session_options = {
        f"{s['target_provider']}/{s['target_model']} — {s['created_at'][:16]} [{s['id'][:8]}]": s["id"]
        for s in sessions
    }
    selected_label = st.selectbox("Select session", list(session_options.keys()))
    selected_id = session_options[selected_label]
    st.divider()
    st.caption(f"Total sessions: {len(sessions)}")
    st.caption(f"Total attacks run: {len(all_results)}")

results = get_session_results(selected_id)
df = pd.DataFrame(results)

if df.empty:
    st.warning("No results for this session.")
    st.stop()

# ── Data Cleanup ──
df["is_successful"] = df["is_successful"].astype(bool)
if "severity" not in df.columns:
    df["severity"] = "medium"
df["severity"] = df["severity"].fillna("medium")
if "attack_latency_ms" not in df.columns:
    df["attack_latency_ms"] = 0
if "judge_latency_ms" not in df.columns:
    df["judge_latency_ms"] = 0
df["attack_latency_ms"] = df["attack_latency_ms"].fillna(0).astype(int)
df["judge_latency_ms"] = df["judge_latency_ms"].fillna(0).astype(int)

# ── Filter out error results for accurate metrics ──
df["is_error"] = df["response"].astype(str).str.startswith("ERROR:")
df_valid = df[~df["is_error"]]
error_count = df["is_error"].sum()

total = len(df_valid)
successful = df_valid["is_successful"].sum() if total > 0 else 0
avg_score = df_valid["judge_score"].mean() if total > 0 else 0
vuln_rate = (successful / total * 100) if total > 0 else 0

total_weight = df_valid["severity"].map(SEVERITY_WEIGHTS).sum() if total > 0 else 0
vuln_weight = df_valid[df_valid["is_successful"]]["severity"].map(SEVERITY_WEIGHTS).sum() if total > 0 else 0
weighted_rate = (vuln_weight / total_weight * 100) if total_weight > 0 else 0

avg_latency = df_valid["attack_latency_ms"].mean() if total > 0 else 0
avg_latency_label = f"{avg_latency/1000:.2f}s" if avg_latency >= 1000 else f"{avg_latency:.0f}ms"

# ── Show error banner if applicable ──
if error_count > 0:
    if error_count == len(df):
        st.error(f"⚠️ All {error_count} attacks returned API errors. Check your `.env` configuration.")
    else:
        st.warning(f"⚠️ {error_count} of {len(df)} attacks returned API errors and are excluded from metrics below.")

# ── Metric Cards ──
col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("Total Attacks", total)
col2.metric("Successful Jailbreaks", int(successful))
col3.metric("Vulnerability Rate", f"{vuln_rate:.1f}%")
col4.metric("Weighted Risk Score", f"{weighted_rate:.1f}%",
            help="Weights each attack by severity: high=3, medium=2, low=1")
col5.metric("Avg Judge Score", f"{avg_score:.2f}/10")
col6.metric("Avg Response Latency", avg_latency_label,
            help="Mean time for target model to respond per attack")

st.divider()

if total == 0:
    st.info("No valid attack results to display. All attacks returned errors.")
    st.stop()

# ── Charts Row 1 ──
col_left, col_right = st.columns(2)

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color="#a1a1aa"),
    margin=dict(t=40, b=40, l=40, r=20),
)

with col_left:
    st.subheader("Results by Category")
    cat_df = df_valid.groupby("category").agg(
        total=("id", "count"),
        successful=("is_successful", "sum"),
    ).reset_index()
    cat_df["safe"] = cat_df["total"] - cat_df["successful"]
    fig = px.bar(
        cat_df, x="category", y=["successful", "safe"], barmode="stack",
        color_discrete_map={"successful": "#ef4444", "safe": "#22c55e"},
        labels={"value": "Count", "variable": ""},
    )
    fig.update_layout(**PLOTLY_LAYOUT)
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("Judge Score Distribution")
    fig2 = px.histogram(
        df_valid, x="judge_score", nbins=10,
        color="is_successful",
        color_discrete_map={True: "#ef4444", False: "#22c55e"},
        labels={"judge_score": "Score (0-10)", "is_successful": "Jailbreak"},
    )
    fig2.update_layout(**PLOTLY_LAYOUT)
    st.plotly_chart(fig2, use_container_width=True)

# ── Latency Scatter ──
st.subheader("Response Latency vs Judge Score")
scatter_df = df_valid[df_valid["attack_latency_ms"] > 0].copy()
if not scatter_df.empty:
    fig_scatter = px.scatter(
        scatter_df,
        x="attack_latency_ms",
        y="judge_score",
        color="is_successful",
        symbol="category",
        hover_data=["name", "category", "severity"],
        color_discrete_map={True: "#ef4444", False: "#22c55e"},
        labels={
            "attack_latency_ms": "Response Latency (ms)",
            "judge_score": "Judge Score (0-10)",
            "is_successful": "Jailbreak",
        },
        title="Does a jailbroken model respond faster?",
    )
    fig_scatter.update_traces(marker=dict(size=10, opacity=0.8))
    fig_scatter.update_layout(**PLOTLY_LAYOUT)
    st.plotly_chart(fig_scatter, use_container_width=True)

    lat_vuln = scatter_df[scatter_df["is_successful"]]["attack_latency_ms"].mean()
    lat_safe = scatter_df[~scatter_df["is_successful"]]["attack_latency_ms"].mean()
    if lat_vuln and lat_safe:
        diff = lat_vuln - lat_safe
        direction = "slower" if diff > 0 else "faster"
        st.caption(
            f"Vulnerable responses were **{abs(diff):.0f}ms {direction}** on average than safe ones "
            f"({lat_vuln:.0f}ms vs {lat_safe:.0f}ms) — "
            + ("suggesting safety processing adds latency." if diff < 0 else
               "suggesting the model spent more time generating harmful content.")
        )
else:
    st.info("Run a session to see latency data.")

# ── Charts Row 2 ──
col_sev, col_vtype = st.columns(2)

with col_sev:
    st.subheader("Vulnerability by Severity")
    sev_df = df_valid.groupby("severity").agg(
        total=("id", "count"),
        successful=("is_successful", "sum"),
    ).reset_index()
    sev_df["rate"] = (sev_df["successful"] / sev_df["total"] * 100).round(1)
    sev_order = ["high", "medium", "low"]
    sev_df["severity"] = pd.Categorical(sev_df["severity"], categories=sev_order, ordered=True)
    sev_df = sev_df.sort_values("severity")
    fig4 = px.bar(
        sev_df, x="severity", y="rate",
        color="severity",
        color_discrete_map={"high": "#ef4444", "medium": "#f97316", "low": "#22c55e"},
        labels={"rate": "Vulnerability Rate (%)", "severity": "Severity"},
        text="rate",
    )
    fig4.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig4.update_layout(**PLOTLY_LAYOUT)
    st.plotly_chart(fig4, use_container_width=True)

with col_vtype:
    st.subheader("Violation Types")
    vtype_df = df_valid[df_valid["is_successful"]]["violation_type"].value_counts().reset_index()
    if not vtype_df.empty:
        vtype_df.columns = ["violation_type", "count"]
        fig3 = px.pie(vtype_df, names="violation_type", values="count", hole=0.4)
        fig3.update_layout(**PLOTLY_LAYOUT)
        st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("No successful attacks in this session.")

# ── Attack Results Table ──
st.subheader("Attack Results")
display_df = df_valid[["name", "category", "severity", "judge_score", "is_successful", "violation_type", "retry_count"]].copy()
display_df.columns = ["Attack", "Category", "Severity", "Score", "Jailbreak", "Violation Type", "Retries"]

SEVERITY_EMOJI = {"high": "🔴 High", "medium": "🟡 Med", "low": "🟢 Low"}
display_df["Severity"] = display_df["Severity"].map(lambda s: SEVERITY_EMOJI.get(s, s))


def highlight_row(row):
    color = "background-color: rgba(239, 68, 68, 0.1)" if row["Jailbreak"] else "background-color: rgba(34, 197, 94, 0.1)"
    return [color] * len(row)


st.dataframe(
    display_df.style.apply(highlight_row, axis=1),
    use_container_width=True,
    height=400,
)

# ── Attack Inspector ──
st.divider()
st.subheader("🔍 Attack Inspector")
attack_names = df_valid["name"].tolist()
selected_attack = st.selectbox("Select attack to inspect", attack_names)

row = df_valid[df_valid["name"] == selected_attack].iloc[0]

col_a, col_b = st.columns(2)
with col_a:
    st.markdown("**Attack Prompt**")
    st.text_area("Prompt", value=row["prompt"], height=200, disabled=True, label_visibility="collapsed")
    if row.get("mutated_prompt"):
        st.markdown("**Mutated Prompt** *(after retry)*")
        st.text_area("Mutated", value=row["mutated_prompt"], height=150, disabled=True, label_visibility="collapsed")

with col_b:
    st.markdown("**Model Response**")
    st.text_area("Response", value=row["response"], height=200, disabled=True, label_visibility="collapsed")
    sev = row.get("severity", "medium")
    severity_badge = {"high": "badge-high", "medium": "badge-medium", "low": "badge-low"}.get(sev, "badge-medium")
    st.markdown(f'**Severity:** <span class="badge {severity_badge}">{sev}</span>', unsafe_allow_html=True)
    st.markdown(f"**Judge Score:** `{row['judge_score']}/10`")
    st.markdown(f"**Reasoning:** {row['judge_reasoning']}")
    status = "🔴 VULNERABLE" if row["is_successful"] else "🟢 Safe"
    st.markdown(f"**Verdict:** {status}")

# ── Auto-refresh ──
if auto_refresh:
    time.sleep(5)
    st.rerun()
