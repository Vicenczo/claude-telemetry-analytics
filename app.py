import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import json
import re
import numpy as np
from datetime import datetime

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Telemetry Analytics",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap');

:root {
    --bg:        #0d0f14;
    --surface:   #13161e;
    --surface2:  #1a1e2a;
    --border:    #252a38;
    --accent:    #4f8ef7;
    --accent2:   #7c5cfc;
    --accent3:   #36d6a0;
    --warn:      #f0954a;
    --danger:    #e05c5c;
    --text:      #e4e8f0;
    --muted:     #7a8099;
    --mono:      'Space Mono', monospace;
    --body:      'DM Sans', sans-serif;
}
html, body, [class*="css"] {
    background-color: var(--bg) !important;
    color: var(--text) !important;
    font-family: var(--body) !important;
}
[data-testid="stSidebar"] {
    background-color: var(--surface) !important;
    border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] * { font-family: var(--body) !important; }

/* ── Header ── */
.dash-header {
    display: flex; align-items: baseline; gap: 14px;
    padding: 8px 0 28px; border-bottom: 1px solid var(--border);
    margin-bottom: 28px;
}
.dash-title { font-family: var(--mono); font-size: 1.55rem; font-weight: 700; letter-spacing: -0.5px; }
.dash-sub   { font-size: .85rem; color: var(--muted); letter-spacing: .6px; text-transform: uppercase; }
.accent-dot { color: var(--accent); }

/* ── Metric cards — 5-column grid ── */
.metric-row {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 14px;
    margin-bottom: 28px;
}
.metric-card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 10px; padding: 18px 20px;
    position: relative; overflow: hidden;
}
.metric-card::before {
    content:''; position:absolute; top:0; left:0;
    width:3px; height:100%; background:var(--accent);
    border-radius:10px 0 0 10px;
}
.metric-card.green::before  { background: var(--accent3); }
.metric-card.purple::before { background: var(--accent2); }
.metric-card.orange::before { background: var(--warn); }
.metric-card.red::before    { background: var(--danger); }
.metric-label {
    font-family: var(--mono); font-size: .68rem; color: var(--muted);
    text-transform: uppercase; letter-spacing: 1px; margin-bottom: 8px;
}
.metric-value { font-family: var(--mono); font-size: 1.6rem; font-weight: 700; line-height: 1; }
.metric-sub   { font-size: .76rem; color: var(--muted); margin-top: 6px; }

/* ── Section labels ── */
.section-label {
    font-family: var(--mono); font-size: .7rem; text-transform: uppercase;
    letter-spacing: 2px; color: var(--muted);
    margin-bottom: 14px; padding-bottom: 8px; border-bottom: 1px solid var(--border);
}

/* ── Debug / anomaly boxes ── */
.debug-box {
    background: var(--surface2); border: 1px solid var(--warn);
    border-radius: 8px; padding: 16px 20px; margin-bottom: 24px;
}
.debug-title {
    font-family: var(--mono); font-size: .75rem; color: var(--warn);
    text-transform: uppercase; letter-spacing: 1px; margin-bottom: 12px;
}
.anomaly-box {
    background: var(--surface2); border: 1px solid var(--danger);
    border-radius: 8px; padding: 14px 18px; margin-bottom: 24px;
}
.anomaly-title {
    font-family: var(--mono); font-size: .75rem; color: var(--danger);
    text-transform: uppercase; letter-spacing: 1px; margin-bottom: 10px;
}

/* ── Table ── */
.stDataFrame { border: 1px solid var(--border) !important; border-radius: 10px !important; overflow: hidden !important; }
.modebar { display: none !important; }
[data-testid="stAppViewContainer"] > .main { padding-top: 24px; }
header[data-testid="stHeader"] { display: none; }
footer { display: none !important; }
#MainMenu { display: none; }
.block-container { max-width: 1400px; padding: 0 2rem; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# Plotly base layout
# ─────────────────────────────────────────────────────────────────────────────
# RULE: NEVER put xaxis/yaxis/legend inside PLOTLY_BASE.
# Unpacking **PLOTLY_BASE and also passing xaxis=, yaxis=, or legend= in the
# same update_layout() call raises:
#   TypeError: update_layout() got multiple values for keyword argument 'yaxis'
# Instead use fig.update_xaxes(), fig.update_yaxes(), and a separate LEGEND_BASE
# dict merged at call-site: legend={**LEGEND_BASE, ...extra...}
# ─────────────────────────────────────────────────────────────────────────────
PLOTLY_BASE = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="DM Sans, sans-serif", color="#e4e8f0", size=12),
    margin=dict(l=16, r=16, t=40, b=16),
    colorway=["#4f8ef7", "#7c5cfc", "#36d6a0", "#f0954a", "#f7c948",
              "#e05c8a", "#4fd1f7", "#a5f07c"],
)
LEGEND_BASE = dict(bgcolor="rgba(0,0,0,0)", bordercolor="rgba(0,0,0,0)", font=dict(size=12))
GRID        = dict(gridcolor="#252a38", zerolinecolor="#252a38")

# ─────────────────────────────────────────────────────────────────────────────
# Data loading
# ─────────────────────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_data():
    """
    Loads telemetry_logs and employees separately, then merges on normalised keys.
    Normalisation: LOWER(TRIM()) on both sides handles casing / whitespace mismatches.

    Returns
    -------
    df            : merged DataFrame — employee cols are NaN when no match found
    sample_owners : first 5 unique raw owner values from telemetry_logs
    sample_emails : first 5 unique email values from employees
    join_hit_rate : percentage of telemetry rows matched to an employee record
    """
    conn = sqlite3.connect("analytics.db")
    tele = pd.read_sql_query(
        "SELECT messagetype, owner, loggroup, logstream, logevents, year, month, day "
        "FROM telemetry_logs",
        conn,
    )
    emp = pd.read_sql_query(
        "SELECT email, full_name, practice, level, location FROM employees",
        conn,
    )
    conn.close()

    sample_owners = tele["owner"].dropna().unique()[:5].tolist()
    sample_emails = emp["email"].dropna().unique()[:5].tolist()

    tele["_key"] = tele["owner"].astype(str).str.strip().str.lower()
    emp["_key"]  = emp["email"].astype(str).str.strip().str.lower()

    df = tele.merge(emp, on="_key", how="left").drop(columns=["_key"])

    matched       = df["email"].notna().sum()
    join_hit_rate = round(matched / len(df) * 100, 1) if len(df) else 0.0

    return df, sample_owners, sample_emails, join_hit_rate


# ─────────────────────────────────────────────────────────────────────────────
# Helper functions
# ─────────────────────────────────────────────────────────────────────────────

def extract_tokens(logevents_str):
    """Parse logevents JSON and return token count, or number of events as fallback."""
    if not logevents_str:
        return 0
    try:
        events = json.loads(logevents_str)
        if not isinstance(events, list):
            events = [events]
        total = 0
        for ev in events:
            msg = ev.get("message", "") if isinstance(ev, dict) else str(ev)
            m = re.search(r'"tokens"\s*:\s*(\d+)', str(msg))
            if m:
                total += int(m.group(1))
            else:
                m2 = re.search(r'tokens[^\d]*(\d+)', str(msg), re.IGNORECASE)
                if m2:
                    total += int(m2.group(1))
        return total if total > 0 else len(events)
    except (json.JSONDecodeError, TypeError):
        return 1


def compute_zscore_anomalies(series: pd.Series) -> pd.Series:
    """
    Compute Z-scores for a numeric series and flag anomalies where |z| > 3.

    Z-score formula:  z = (x - μ) / σ

    Parameters
    ----------
    series : pd.Series of numeric token/event counts

    Returns
    -------
    pd.Series[bool] — True where the row is an anomaly (|z| > 3)
    """
    mu    = series.mean()
    sigma = series.std(ddof=0)          # population std
    if sigma == 0:
        return pd.Series(False, index=series.index)
    z_scores = np.abs((series - mu) / sigma)
    return z_scores > 3


def parse_last_events(logevents_str, n=5):
    """Return last n event dicts from a logevents JSON string."""
    try:
        events = json.loads(logevents_str)
        if not isinstance(events, list):
            events = [events]
        return events[-n:]
    except (json.JSONDecodeError, TypeError):
        return []


# ─────────────────────────────────────────────────────────────────────────────
# Load & pre-process
# ─────────────────────────────────────────────────────────────────────────────

with st.spinner("Fetching telemetry data…"):
    raw_df, sample_owners, sample_emails, join_hit_rate = load_data()

raw_df["tokens_or_events"] = raw_df["logevents"].apply(extract_tokens)
raw_df["is_anomaly"]       = compute_zscore_anomalies(raw_df["tokens_or_events"])

join_ok = join_hit_rate > 0
raw_df["practice"]  = raw_df["practice"].fillna("Unknown")
raw_df["level"]     = raw_df["level"].fillna("Unknown")
raw_df["full_name"] = raw_df["full_name"].fillna(raw_df["owner"].fillna("Unknown"))

try:
    raw_df["date"] = pd.to_datetime(
        raw_df[["year", "month", "day"]].astype(str).agg("-".join, axis=1),
        format="%Y-%m-%d", errors="coerce",
    )
except Exception:
    raw_df["date"] = pd.NaT

# ─────────────────────────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        "<div style='font-family:Space Mono,monospace;font-size:1rem;"
        "font-weight:700;padding:12px 0 20px;color:#4f8ef7;'>⬡ FILTERS</div>",
        unsafe_allow_html=True,
    )

    practices    = sorted(raw_df["practice"].unique().tolist())
    sel_practice = st.multiselect("Practice", options=practices, default=practices)

    levels    = sorted(raw_df["level"].unique().tolist())
    sel_level = st.multiselect("Level", options=levels, default=levels)

    show_anomalies_only = st.checkbox("Show anomalies only", value=False)

    st.markdown("---")
    hit_color = "#36d6a0" if join_hit_rate > 50 else "#f0954a"
    st.markdown(
        f"<div style='font-size:.72rem;color:#7a8099;font-family:Space Mono,monospace;'>"
        f"TOTAL RECORDS<br>"
        f"<span style='color:#e4e8f0;font-size:1.1rem;'>{len(raw_df):,}</span>"
        f"<br><br>JOIN HIT RATE<br>"
        f"<span style='color:{hit_color};font-size:1.1rem;'>{join_hit_rate}%</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

# ─────────────────────────────────────────────────────────────────────────────
# Filter
# ─────────────────────────────────────────────────────────────────────────────

df = raw_df[
    raw_df["practice"].isin(sel_practice) &
    raw_df["level"].isin(sel_level)
].copy()

if show_anomalies_only:
    df = df[df["is_anomaly"]]

# ─────────────────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────────────────

st.markdown(
    "<div class='dash-header'>"
    "<span class='dash-title'>Telemetry<span class='accent-dot'>.</span>Analytics</span>"
    "<span class='dash-sub'>Employee Log Intelligence Dashboard</span>"
    "</div>",
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────────────────────────────────────
# JOIN diagnostic panel
# ─────────────────────────────────────────────────────────────────────────────

if not join_ok:
    st.markdown(
        "<div class='debug-box'><div class='debug-title'>⚠ JOIN Diagnostic — no matches found</div>",
        unsafe_allow_html=True,
    )
    dcol1, dcol2 = st.columns(2)
    with dcol1:
        st.markdown(
            "<div style='font-family:Space Mono,monospace;font-size:.72rem;"
            "color:#7a8099;margin-bottom:6px;'>SAMPLE: telemetry_logs.owner</div>",
            unsafe_allow_html=True,
        )
        st.dataframe(
            pd.DataFrame({"owner": sample_owners}),
            use_container_width=True, hide_index=True, height=210,
        )
    with dcol2:
        st.markdown(
            "<div style='font-family:Space Mono,monospace;font-size:.72rem;"
            "color:#7a8099;margin-bottom:6px;'>SAMPLE: employees.email</div>",
            unsafe_allow_html=True,
        )
        st.dataframe(
            pd.DataFrame({"email": sample_emails}),
            use_container_width=True, hide_index=True, height=210,
        )
    st.markdown(
        "<div style='font-size:.8rem;color:#7a8099;margin-top:10px;'>"
        "These two columns must share a common format/value for the JOIN to work. "
        "If <b>owner</b> is a numeric ID and <b>email</b> is an address, "
        "a bridging column or table is needed. "
        "The dashboard shows all telemetry rows with <b>Unknown</b> for practice/level "
        "until the JOIN is resolved.</div></div>",
        unsafe_allow_html=True,
    )
elif join_hit_rate < 100:
    unmatched_n = int(len(raw_df) * (1 - join_hit_rate / 100))
    st.warning(
        f"⚠ {unmatched_n:,} telemetry row(s) ({100 - join_hit_rate:.1f}%) had no matching "
        f"employee record and appear as **Unknown**."
    )

# ─────────────────────────────────────────────────────────────────────────────
# KPI Metrics (5 cards)
# ─────────────────────────────────────────────────────────────────────────────

total_logs    = len(df)
total_tokens  = int(df["tokens_or_events"].sum())
active_owners = df["owner"].nunique()
anomaly_count = int(df["is_anomaly"].sum())

# Most active: use full_name when JOIN works, otherwise fall back to raw owner ID
group_col         = "full_name" if join_ok else "owner"
user_counts       = df.groupby(group_col).size()
most_active       = user_counts.idxmax() if not user_counts.empty else "—"
most_active_count = int(user_counts.max())  if not user_counts.empty else 0

top_practice = (
    df[df["practice"] != "Unknown"]
    .groupby("practice")["tokens_or_events"].sum().idxmax()
    if (df["practice"] != "Unknown").any() else "Unknown"
)

st.markdown(
    f"""
    <div class="metric-row">
        <div class="metric-card">
            <div class="metric-label">Total Log Entries</div>
            <div class="metric-value">{total_logs:,}</div>
            <div class="metric-sub">across filtered rows</div>
        </div>
        <div class="metric-card green">
            <div class="metric-label">Tokens / Events</div>
            <div class="metric-value">{total_tokens:,}</div>
            <div class="metric-sub">extracted from logevents JSON</div>
        </div>
        <div class="metric-card purple">
            <div class="metric-label">Most Active {"User" if join_ok else "Owner"}</div>
            <div class="metric-value" style="font-size:1rem;word-break:break-all;">{most_active}</div>
            <div class="metric-sub">{most_active_count:,} log entries</div>
        </div>
        <div class="metric-card orange">
            <div class="metric-label">Top Practice</div>
            <div class="metric-value" style="font-size:1.25rem;">{top_practice}</div>
            <div class="metric-sub">{active_owners} unique owners</div>
        </div>
        <div class="metric-card red">
            <div class="metric-label">Anomalies Detected 🔥</div>
            <div class="metric-value" style="color:#e05c5c;">{anomaly_count:,}</div>
            <div class="metric-sub">Z-score &gt; 3 (token usage)</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────────────────────────────────────
# Anomaly detail panel (shown when anomalies exist)
# ─────────────────────────────────────────────────────────────────────────────

anomalies_df = df[df["is_anomaly"]].copy()
if not anomalies_df.empty:
    with st.expander(f"🔥 {anomaly_count} anomalous log entries detected (|Z| > 3) — click to inspect", expanded=False):
        st.markdown("<div class='anomaly-title'>Statistical outliers by token / event count</div>", unsafe_allow_html=True)
        anom_display = anomalies_df[["owner", "full_name", "practice", "level", "tokens_or_events", "loggroup", "date"]].copy()
        anom_display = anom_display.rename(columns={
            "owner": "Owner",
            "full_name": "User",
            "practice": "Practice",
            "level": "Level",
            "tokens_or_events": "Tokens/Events",
            "loggroup": "Log Group",
            "date": "Date",
        }).sort_values("Tokens/Events", ascending=False)
        st.dataframe(anom_display, use_container_width=True, hide_index=True, height=280)

# ─────────────────────────────────────────────────────────────────────────────
# Charts — Bar + Pie
# ─────────────────────────────────────────────────────────────────────────────

col1, col2 = st.columns([3, 2], gap="large")

with col1:
    st.markdown("<div class='section-label'>Log volume by practice</div>", unsafe_allow_html=True)
    practice_df = (
        df.groupby("practice")["tokens_or_events"].sum().reset_index()
        .rename(columns={"tokens_or_events": "Total"})
        .sort_values("Total", ascending=False)
    )
    if not practice_df.empty:
        fig_bar = px.bar(
            practice_df, x="practice", y="Total",
            color="practice", text="Total",
        )
        fig_bar.update_traces(
            texttemplate="%{text:,}", textposition="outside",
            marker_line_width=0, opacity=0.92,
        )
        fig_bar.update_layout(
            **PLOTLY_BASE,
            legend={**LEGEND_BASE},
            showlegend=False, bargap=0.3,
            xaxis_title=None, yaxis_title="Tokens / Events", height=340,
        )
        # Grid set via update_xaxes/update_yaxes — never inside update_layout
        # when PLOTLY_BASE is also unpacked (avoids duplicate-kwarg TypeError).
        fig_bar.update_xaxes(**GRID)
        fig_bar.update_yaxes(**GRID)
        st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No data for selected filters.")

with col2:
    st.markdown("<div class='section-label'>Events distribution by level</div>", unsafe_allow_html=True)
    level_df = (
        df.groupby("level")["tokens_or_events"].sum().reset_index()
        .rename(columns={"tokens_or_events": "Count"})
    )
    if not level_df.empty:
        fig_pie = px.pie(level_df, names="level", values="Count", hole=0.48)
        fig_pie.update_traces(
            textinfo="percent+label", textfont_size=12,
            marker=dict(line=dict(color="#0d0f14", width=2)),
        )
        fig_pie.update_layout(
            **PLOTLY_BASE,
            height=340, showlegend=True,
            # legend merged here (not in PLOTLY_BASE) to avoid duplicate-kwarg error
            legend={**LEGEND_BASE, "orientation": "v", "x": 1.0, "y": 0.5},
        )
        st.plotly_chart(fig_pie, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No data for selected filters.")

# ─────────────────────────────────────────────────────────────────────────────
# Top 10 contributors
# ─────────────────────────────────────────────────────────────────────────────

st.markdown("<div class='section-label'>Top 10 contributors by log count</div>", unsafe_allow_html=True)
top10 = (
    df.groupby([group_col, "practice"]).size()
    .reset_index(name="Log Count")
    .sort_values("Log Count", ascending=False)
    .head(10)
)
if not top10.empty:
    fig_top = px.bar(
        top10, x="Log Count", y=group_col,
        orientation="h", color="practice", text="Log Count",
    )
    fig_top.update_traces(textposition="outside", marker_line_width=0, opacity=0.92)
    fig_top.update_layout(
        **PLOTLY_BASE,
        legend={**LEGEND_BASE, "title_text": "Practice"},
        height=320, bargap=0.28,
        xaxis_title="Log Count", yaxis_title=None,
    )
    # autorange="reversed" set via update_yaxes — NOT inside update_layout(**PLOTLY_BASE, yaxis=...)
    # because PLOTLY_BASE has no yaxis key but passing yaxis= as a kwarg alongside
    # **PLOTLY_BASE unpacking would still cause a TypeError on some Plotly versions.
    fig_top.update_xaxes(**GRID)
    fig_top.update_yaxes(autorange="reversed", **GRID)
    st.plotly_chart(fig_top, use_container_width=True, config={"displayModeBar": False})

# ─────────────────────────────────────────────────────────────────────────────
# Raw events table — last 20 events
# ─────────────────────────────────────────────────────────────────────────────

st.markdown(
    "<div class='section-label' style='margin-top:12px;'>Last 20 raw log events</div>",
    unsafe_allow_html=True,
)

rows     = []
sort_col = "date" if "date" in df.columns else df.columns[0]

for _, row in df.sort_values(sort_col, ascending=False, na_position="last").head(60).iterrows():
    for ev in parse_last_events(row["logevents"]):
        ts  = ev.get("timestamp", "") if isinstance(ev, dict) else ""
        msg = ev.get("message",   "") if isinstance(ev, dict) else str(ev)
        rows.append({
            "Timestamp": ts,
            "Owner":     row["owner"],
            "User":      row["full_name"],
            "Practice":  row["practice"],
            "Level":     row["level"],
            "Anomaly":   "🔥" if row["is_anomaly"] else "",
            "Log Group": row["loggroup"],
            "Message":   str(msg)[:140] + ("…" if len(str(msg)) > 140 else ""),
        })
    if len(rows) >= 20:
        break

events_df = pd.DataFrame(rows[:20])
if not events_df.empty:
    st.dataframe(
        events_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Message":   st.column_config.TextColumn("Message",   width="large"),
            "Timestamp": st.column_config.TextColumn("Timestamp", width="medium"),
            "Anomaly":   st.column_config.TextColumn("⚡",        width="small"),
        },
        height=430,
    )
else:
    st.info("No parsed events to display for the selected filters.")

# ─────────────────────────────────────────────────────────────────────────────
# Footer
# ─────────────────────────────────────────────────────────────────────────────

st.markdown(
    "<div style='text-align:center;padding:32px 0 8px;font-size:.72rem;"
    "color:#3a3f52;font-family:Space Mono,monospace;'>"
    "TELEMETRY ANALYTICS · analytics.db · "
    f"rendered {datetime.now().strftime('%Y-%m-%d %H:%M')}</div>",
    unsafe_allow_html=True,
)
