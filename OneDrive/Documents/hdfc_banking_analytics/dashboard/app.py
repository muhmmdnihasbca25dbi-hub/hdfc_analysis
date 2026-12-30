import sqlite3
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Domain D – Channels and Spend",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Rocker-inspired dark UI (charcoal cards, subtle borders, multi-accent palette)
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0f1115;
        color: #eef2f7;
    }
    .block-container {
        padding-top: 2.2rem;
        padding-bottom: 1rem;
    }
    section[data-testid="stSidebar"] {
        background-color: #13161c;
        border-right: 1px solid #262b36;
    }
    div[data-testid="stTabs"] [data-baseweb="tab-list"] {
        gap: 8px;
        border-bottom: 1px solid #262b36;
        margin-bottom: 0.75rem;
    }
    div[data-testid="stTabs"] button[data-baseweb="tab"] {
        color: #9aa4b2 !important;
        background-color: #171a21 !important;
        border: 1px solid #262b36 !important;
        border-bottom: none !important;
        border-radius: 8px 8px 0 0 !important;
        padding: 8px 18px !important;
        font-weight: 600 !important;
    }
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {
        color: #ffffff !important;
        background-color: #1f2633 !important;
        border-top: 2px solid #2979ff !important;
    }
    .rocker-topbar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: #171a21;
        border: 1px solid #262b36;
        border-radius: 10px;
        padding: 12px 18px;
        margin-bottom: 12px;
    }
    .rocker-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #f8fafc;
        margin: 0;
    }
    .rocker-sub {
        font-size: 0.82rem;
        color: #94a3b8;
        margin: 2px 0 0 0;
    }
    .rocker-pill {
        background: rgba(41, 121, 255, 0.14);
        border: 1px solid rgba(41, 121, 255, 0.4);
        color: #7cc4ff;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    div[data-testid="stMetric"] {
        background-color: #171a21;
        border: 1px solid #262b36;
        border-radius: 10px;
        padding: 12px 14px;
    }
    div[data-testid="stMetric"] label {
        color: #94a3b8 !important;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #f8fafc !important;
    }
    .section-label {
        font-size: 0.9rem;
        font-weight: 700;
        color: #e2e8f0;
        margin: 0.65rem 0 0.25rem 0;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #262b36;
        border-radius: 10px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

BASE_DIR = Path(__file__).resolve().parents[2]
ACCENT_BLUE = "#2979ff"
ACCENT_CYAN = "#00d2ff"
ACCENT_CORAL = "#ff4d6d"
ACCENT_AMBER = "#ff9f1c"
ACCENT_GREEN = "#00c853"


def format_inr_compact(value: float, threshold: float = 1_000_000.0) -> str:
    """Format INR with decimal points once past threshold (Lakhs / Crores)."""
    abs_val = abs(value)
    sign = "-" if value < 0 else ""
    if abs_val < threshold:
        return f"{sign}₹{abs_val:,.2f}"
    if abs_val >= 10_000_000.0:
        return f"{sign}₹{abs_val / 10_000_000.0:.2f} Cr"
    return f"{sign}₹{abs_val / 100_000.0:.2f} L"


def find_db_path() -> Path:
    """
    Locate the HDFC SQLite database from the project root.

    Expected project structure:
    hdfc_banking_analytics/
        .hdfc/
            dashboard/
                app.py
        data/
            processed/
                hdfc_clean.db
    """
    expected_db = BASE_DIR / "data" / "processed" / "hdfc_clean.db"

    if expected_db.is_file():
        return expected_db

    # Fallback: search the project folder in case the database was moved.
    db_files = list(BASE_DIR.rglob("hdfc_clean.db"))
    if db_files:
        return db_files[0]

    st.error(
        "SQLite database not found. Expected it at: "
        f"{expected_db}"
    )
    st.stop()


DB_PATH = find_db_path()


@st.cache_data
def get_db_objects(db_path: str):
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
        ).fetchall()
        names = {r[0] for r in rows}
        cols = {}
        for name in names:
            info = conn.execute(f'PRAGMA table_info("{name}")').fetchall()
            cols[name] = [c[1] for c in info]
    return names, cols


@st.cache_data
def run_query(db_path: str, sql: str, params: tuple = ()) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def pick_source(objects, cols, preferred, fallback_col):
    for name in preferred:
        if name in objects and fallback_col in cols.get(name, []):
            return name
    for name in preferred:
        if name in objects:
            return name
    return None


def pick_col(cols_list, candidates):
    lower_map = {c.lower(): c for c in cols_list}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


def style_fig(fig, height=245, showlegend=False):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#171a21",
        plot_bgcolor="#171a21",
        font=dict(color="#e2e8f0", size=11),
        margin=dict(l=24, r=24, t=44, b=26),
        showlegend=showlegend,
        height=height,
    )
    fig.update_xaxes(gridcolor="#232834", zerolinecolor="#232834")
    fig.update_yaxes(gridcolor="#232834", zerolinecolor="#232834")
    return fig


if not DB_PATH.exists():
    st.error(f"SQLite DB kandilla: {DB_PATH}")
    st.stop()

db_objects, db_cols = get_db_objects(str(DB_PATH))

txn_src = pick_source(db_objects, db_cols, ["v_transactions", "transactions", "txn"], "channel")
cust_src = pick_source(db_objects, db_cols, ["v_customers", "customers", "customer_features"], "segment")

st.sidebar.markdown("### Rocker Filters")
st.sidebar.caption(f"DB: `{DB_PATH.relative_to(BASE_DIR)}`")

if not txn_src:
    st.error(f"Transactions table/view kandilla. Available DB objects: {sorted(db_objects)}")
    st.stop()

t_cols = db_cols.get(txn_src, [])
c_cols = db_cols.get(cust_src, []) if cust_src else []

col_channel = pick_col(t_cols, ["channel"])
col_date = pick_col(t_cols, ["txn_date", "transaction_date", "date"])
col_dir = pick_col(t_cols, ["direction", "txn_type", "type"])
col_amt = pick_col(t_cols, ["amount_inr", "amount", "txn_amount"])
col_cat = pick_col(t_cols, ["merchant_category", "category"])
col_t_cust = pick_col(t_cols, ["customer_id", "cust_id"])

col_segment = pick_col(c_cols, ["segment", "customer_segment"])
col_c_cust = pick_col(c_cols, ["customer_id", "cust_id"])

can_join_cust = bool(cust_src and col_segment and col_t_cust and col_c_cust)

segments = ["All"]
if can_join_cust:
    seg_df = run_query(
        str(DB_PATH),
        f'SELECT DISTINCT "{col_segment}" AS seg FROM "{cust_src}" WHERE "{col_segment}" IS NOT NULL ORDER BY seg',
    )
    segments += seg_df["seg"].astype(str).tolist()

channels = ["All"]
if col_channel:
    ch_df = run_query(
        str(DB_PATH),
        f'SELECT DISTINCT "{col_channel}" AS ch FROM "{txn_src}" WHERE "{col_channel}" IS NOT NULL ORDER BY ch',
    )
    channels += ch_df["ch"].astype(str).tolist()

selected_segment = st.sidebar.selectbox("Segment", segments)
selected_channel = st.sidebar.selectbox("Channel", channels)

join_sql = (
    f'JOIN "{cust_src}" c ON c."{col_c_cust}" = t."{col_t_cust}"'
    if can_join_cust
    else ""
)

clauses = []
params = []
if can_join_cust and selected_segment != "All":
    clauses.append(f'c."{col_segment}" = ?')
    params.append(selected_segment)
if col_channel and selected_channel != "All":
    clauses.append(f't."{col_channel}" = ?')
    params.append(selected_channel)

where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
debit_cond = f"t.\"{col_dir}\" = 'Debit'" if col_dir else "1=1"
debit_where = f"{where_sql} AND {debit_cond}" if where_sql else f"WHERE {debit_cond}"

st.markdown(
    """
    <div class="rocker-topbar">
        <div>
            <p class="rocker-title">Domain D – Channels and Spend</p>
            <p class="rocker-sub">Reader: Head of Digital Channels &nbsp;|&nbsp; Decision: Where to put channel effort?</p>
        </div>
        <span class="rocker-pill">Rocker Dark UI</span>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_overview, tab_detail = st.tabs(["Overview", "Detail"])

# ==================== TAB 1: OVERVIEW ====================
with tab_overview:
    if not can_join_cust:
        st.warning(f"Customer/segment join skip cheythu. Available tables: {sorted(db_objects)}")

    amt_expr = f'CAST(t."{col_amt}" AS REAL)' if col_amt else "0.0"

    kpi_df = run_query(
        str(DB_PATH),
        (
            "SELECT "
            "COUNT(*) AS total_txns, "
            f"SUM(CASE WHEN {debit_cond} THEN 1 ELSE 0 END) AS debit_txns, "
            f"ROUND(SUM(CASE WHEN {debit_cond} THEN {amt_expr} ELSE 0 END), 2) AS total_debit_spend, "
            f"ROUND(AVG(CASE WHEN {debit_cond} THEN {amt_expr} END), 2) AS mean_debit "
            f'FROM "{txn_src}" t {join_sql} {where_sql}'
        ),
        tuple(params),
    )

    median_debit = 0.0
    if col_amt:
        med_df = run_query(
            str(DB_PATH),
            (
                "WITH d AS ("
                f'SELECT CAST(t."{col_amt}" AS REAL) AS amt, '
                f'ROW_NUMBER() OVER (ORDER BY CAST(t."{col_amt}" AS REAL)) AS rn, '
                "COUNT(*) OVER () AS n "
                f'FROM "{txn_src}" t {join_sql} {debit_where}'
                ") "
                "SELECT ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN amt END), 2) AS median_debit FROM d"
            ),
            tuple(params),
        )
        median_debit = float(med_df["median_debit"].iloc[0] or 0.0)

    total_txns = int(kpi_df["total_txns"].iloc[0] or 0)
    total_debit = float(kpi_df["total_debit_spend"].iloc[0] or 0.0)
    mean_debit = float(kpi_df["mean_debit"].iloc[0] or 0.0)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Transactions", f"{total_txns:,}")
    c2.metric(
        "Total Debit Spend (INR)",
        format_inr_compact(total_debit, threshold=1_000_000.0),
        help=f"Exact: ₹{total_debit:,.2f}",
    )
    c3.metric("Mean Debit (INR)", f"₹{mean_debit:,.2f}")
    c4.metric("Median Debit (INR)", f"₹{median_debit:,.2f}")

    r1c1, r1c2 = st.columns(2)
    r2c1, r2c2 = st.columns(2)

    q1 = pd.DataFrame()
    if col_channel:
        q1 = run_query(
            str(DB_PATH),
            (
                f'SELECT t."{col_channel}" AS channel, COUNT(*) AS txns, '
                "ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS share_pct "
                f'FROM "{txn_src}" t {join_sql} {where_sql} '
                f'GROUP BY t."{col_channel}" ORDER BY txns DESC'
            ),
            tuple(params),
        )
        max_share = float(q1["share_pct"].max() or 0.0) if not q1.empty else 0.0
        fig1 = px.bar(
            q1,
            x="channel",
            y="share_pct",
            text=q1["share_pct"].astype(str) + "%",
            title="Channel transaction share across selected filters",
            labels={"channel": "Channel", "share_pct": "Share (%)"},
            color_discrete_sequence=[ACCENT_BLUE],
        )
        fig1.update_traces(
            textposition="outside",
            cliponaxis=False,
            marker_line_color=ACCENT_CYAN,
            marker_line_width=0.6,
        )
        fig1 = style_fig(fig1, height=245)
        fig1.update_yaxes(range=[0, max_share * 1.25 if max_share > 0 else 10])
        r1c1.plotly_chart(fig1, use_container_width=True)

    if col_date:
        q2 = run_query(
            str(DB_PATH),
            (
                f'SELECT SUBSTR(CAST(t."{col_date}" AS TEXT), 1, 7) AS txn_month, COUNT(*) AS transactions '
                f'FROM "{txn_src}" t {join_sql} {where_sql} '
                "GROUP BY txn_month ORDER BY txn_month"
            ),
            tuple(params),
        )
        fig2 = go.Figure()
        fig2.add_trace(
            go.Scatter(
                x=q2["txn_month"],
                y=q2["transactions"],
                mode="lines+markers",
                line=dict(color=ACCENT_CYAN, width=3),
                marker=dict(color=ACCENT_CORAL, size=7),
                fill="tozeroy",
                fillcolor="rgba(0, 210, 255, 0.14)",
            )
        )
        fig2.update_layout(
            title="Monthly transactions (note observed fall; cause not explained)",
            xaxis_title="Month",
            yaxis_title="Transactions (count)",
        )
        fig2 = style_fig(fig2, height=245)
        r1c2.plotly_chart(fig2, use_container_width=True)

    q3 = pd.DataFrame()
    if can_join_cust and col_amt:
        q3 = run_query(
            str(DB_PATH),
            (
                f'SELECT c."{col_segment}" AS segment, COUNT(*) AS debit_txns, '
                f'ROUND(AVG(CAST(t."{col_amt}" AS REAL)), 2) AS avg_debit_inr '
                f'FROM "{txn_src}" t {join_sql} {debit_where} '
                f'GROUP BY c."{col_segment}" ORDER BY avg_debit_inr DESC'
            ),
            tuple(params),
        )
        fig3 = px.bar(
            q3,
            x="segment",
            y="avg_debit_inr",
            title="Average debit amount by customer segment",
            labels={"segment": "Segment", "avg_debit_inr": "Average Debit (INR)"},
            color_discrete_sequence=[ACCENT_AMBER],
        )
        fig3 = style_fig(fig3, height=245)
        r2c1.plotly_chart(fig3, use_container_width=True)

    if col_cat and col_amt:
        q4 = run_query(
            str(DB_PATH),
            (
                f'SELECT t."{col_cat}" AS merchant_category, SUM(CAST(t."{col_amt}" AS REAL)) AS debit_spend_inr '
                f'FROM "{txn_src}" t {join_sql} {debit_where} '
                f'GROUP BY t."{col_cat}" ORDER BY debit_spend_inr DESC LIMIT 5'
            ),
            tuple(params),
        )
        fig4 = px.bar(
            q4,
            x="debit_spend_inr",
            y="merchant_category",
            orientation="h",
            title="Top 5 categories by total debit spend",
            labels={"debit_spend_inr": "Debit Spend (INR)", "merchant_category": "Category"},
            color_discrete_sequence=[ACCENT_CORAL],
        )
        fig4 = style_fig(fig4, height=245)
        fig4.update_yaxes(categoryorder="total ascending")
        r2c2.plotly_chart(fig4, use_container_width=True)

    # Mini tables inside Overview tab
    st.markdown('<div class="section-label">Overview Mini Tables</div>', unsafe_allow_html=True)
    mt1, mt2 = st.columns(2)
    if not q1.empty:
        mt1.caption("Channel Share Summary")
        mt1.dataframe(q1, use_container_width=True, hide_index=True, height=195)
    if not q3.empty:
        mt2.caption("Segment Debit Summary")
        mt2.dataframe(q3, use_container_width=True, hide_index=True, height=195)

# ==================== TAB 2: DETAIL ====================
with tab_detail:
    detail_options = [c for c in channels if c != "All"] or ["UPI"]
    default_idx = detail_options.index(selected_channel) if selected_channel in detail_options else 0
    chosen_channel = st.selectbox("Select one channel for detail view", detail_options, index=default_idx)

    d_clauses = [f't."{col_channel}" = ?'] if col_channel else []
    d_params = [chosen_channel] if col_channel else []
    if can_join_cust and selected_segment != "All":
        d_clauses.append(f'c."{col_segment}" = ?')
        d_params.append(selected_segment)
    d_where = ("WHERE " + " AND ".join(d_clauses)) if d_clauses else ""

    d_col1, d_col2 = st.columns(2)
    dm_df = pd.DataFrame()
    ds_df = pd.DataFrame()

    if col_channel and col_date:
        amt_expr = f'CAST(t."{col_amt}" AS REAL)' if col_amt else "0.0"
        dm_df = run_query(
            str(DB_PATH),
            (
                f'SELECT SUBSTR(CAST(t."{col_date}" AS TEXT), 1, 7) AS txn_month, '
                f'COUNT(*) AS transactions, ROUND(SUM({amt_expr}), 0) AS total_amount_inr '
                f'FROM "{txn_src}" t {join_sql} {d_where} '
                "GROUP BY txn_month ORDER BY txn_month"
            ),
            tuple(d_params),
        )
        d_fig1 = go.Figure()
        d_fig1.add_trace(
            go.Scatter(
                x=dm_df["txn_month"],
                y=dm_df["transactions"],
                mode="lines+markers",
                line=dict(color=ACCENT_BLUE, width=3),
                marker=dict(color=ACCENT_GREEN, size=7),
                fill="tozeroy",
                fillcolor="rgba(41, 121, 255, 0.16)",
            )
        )
        d_fig1.update_layout(
            title=f"{chosen_channel}: Monthly transactions",
            xaxis_title="Month",
            yaxis_title="Transactions (count)",
        )
        d_fig1 = style_fig(d_fig1, height=315)
        d_col1.plotly_chart(d_fig1, use_container_width=True)

    if col_channel and can_join_cust:
        amt_expr = f'CAST(t."{col_amt}" AS REAL)' if col_amt else "0.0"
        ds_df = run_query(
            str(DB_PATH),
            (
                f'SELECT c."{col_segment}" AS segment, COUNT(*) AS transactions, '
                f'ROUND(AVG({amt_expr}), 2) AS avg_amount_inr '
                f'FROM "{txn_src}" t {join_sql} {d_where} '
                f'GROUP BY c."{col_segment}" ORDER BY transactions DESC'
            ),
            tuple(d_params),
        )
        d_fig2 = px.bar(
            ds_df,
            x="segment",
            y="transactions",
            title=f"{chosen_channel}: Segment-wise transactions",
            labels={"segment": "Segment", "transactions": "Transactions (count)"},
            color_discrete_sequence=[ACCENT_GREEN],
        )
        d_fig2 = style_fig(d_fig2, height=315)
        d_col2.plotly_chart(d_fig2, use_container_width=True)

    # Mini tables inside Detail tab
    st.markdown(f'<div class="section-label">{chosen_channel} — Detail Mini Tables</div>', unsafe_allow_html=True)
    dt1, dt2 = st.columns(2)
    if not dm_df.empty:
        dt1.caption("Monthly Breakdown")
        dt1.dataframe(dm_df, use_container_width=True, hide_index=True, height=235)
    if not ds_df.empty:
        dt2.caption("Segment Breakdown")
        dt2.dataframe(ds_df, use_container_width=True, hide_index=True, height=235)
