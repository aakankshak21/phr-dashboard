import streamlit as st
import psycopg2
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date, timedelta

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="PHR Intelligence",
    page_icon="⬡",
    layout="wide"
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
  .stApp { background-color: #f5f6f8; }

  [data-testid="stSidebar"] {
      background-color: #ffffff;
      border-right: 1px solid #e5e7eb;
  }

  .kpi-card {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 10px;
      padding: 20px 24px;
      text-align: center;
  }
  .kpi-label {
      font-size: 12px;
      color: #6b7280;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.06em;
  }
  .kpi-value {
      font-size: 34px;
      font-weight: 700;
      color: #111827;
      margin: 6px 0 0;
  }

  .section-title {
      font-size: 15px;
      font-weight: 600;
      color: #111827;
      margin-bottom: 10px;
  }

  .phr-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
  }
  .phr-table th {
      background: #f9fafb;
      color: #6b7280;
      font-weight: 600;
      text-transform: uppercase;
      font-size: 11px;
      letter-spacing: 0.05em;
      padding: 10px 14px;
      text-align: left;
      border-bottom: 1px solid #e5e7eb;
  }
  .phr-table td {
      padding: 10px 14px;
      border-bottom: 1px solid #f3f4f6;
      color: #374151;
      vertical-align: middle;
  }
  .phr-table tr:last-child td { border-bottom: none; }
  .phr-table tr:hover td { background: #f9fafb; }

  .badge {
      display: inline-block;
      padding: 2px 10px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
  }
  .badge-sent    { background: #d1fae5; color: #065f46; }
  .badge-failed  { background: #fee2e2; color: #991b1b; }
  .badge-skipped { background: #e5e7eb; color: #374151; }
  .badge-none    { background: #f3f4f6; color: #9ca3af; }

  .detail-card {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 10px;
      padding: 20px 24px;
  }
  .detail-label {
      font-size: 11px;
      color: #6b7280;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      font-weight: 600;
  }
  .detail-value {
      font-size: 14px;
      color: #111827;
      font-weight: 500;
      margin: 2px 0 14px;
  }

  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding-top: 1.5rem; }
</style>
""", unsafe_allow_html=True)

# ── DB connection ─────────────────────────────────────────────────────────────
cfg = st.secrets["database"]

@st.cache_resource
def get_conn():
    return psycopg2.connect(
        host=cfg["host"],
        port=int(cfg["port"]),
        dbname=cfg["dbname"],
        user=cfg["user"],
        password=cfg["password"]
    )

def qry(sql, params=None):
    conn = get_conn()
    return pd.read_sql_query(sql, conn, params=params)

# ── Date window ───────────────────────────────────────────────────────────────
today     = date.today()
from_date = today - timedelta(days=6)

# ── Status badge HTML ─────────────────────────────────────────────────────────
def badge(status):
    if not status or str(status) in ("None", "—", "nan") or pd.isna(status):
        return '<span class="badge badge-none">—</span>'
    s   = str(status).lower()
    cls = {"sent": "badge-sent", "failed": "badge-failed", "skipped": "badge-skipped"}.get(s, "badge-none")
    return f'<span class="badge {cls}">{status}</span>'

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⬡ PHR Intelligence")
    st.markdown(
        '<p style="color:#6b7280;font-size:13px;margin-top:-8px;">Real Estate Platform</p>',
        unsafe_allow_html=True
    )
    st.divider()

    users_df = qry(
        "SELECT id, name, COALESCE(pipeline::text,'No Pipeline') AS pipeline "
        "FROM users ORDER BY name"
    )
    options = ["— Select a user —"] + [
        f"{r['name']} · {r['pipeline']}" for _, r in users_df.iterrows()
    ]
    selected_option = st.selectbox("User Lookup", options)

    selected_user_id = None
    if selected_option != "— Select a user —":
        idx = options.index(selected_option) - 1
        selected_user_id = int(users_df.iloc[idx]["id"])

# ── User Detail View ──────────────────────────────────────────────────────────
if selected_user_id:
    user_info = qry("""
        SELECT name, phone, email,
               COALESCE(pipeline::text,'No Pipeline') AS pipeline,
               mobile_status::text  AS mobile_status,
               email_validity::text AS email_validity,
               created_at
        FROM users WHERE id = %s
    """, params=(selected_user_id,))

    phr_history = qry("""
        SELECT phr_sent_date,
               phr_sent_time,
               phr_service::text                        AS phr_service,
               status::text                             AS status,
               COALESCE(failure_reason::text, '—')      AS failure_reason,
               properties_sent_count
        FROM phr_log
        WHERE user_id = %s
        ORDER BY phr_sent_date DESC, phr_sent_time DESC
        LIMIT 30
    """, params=(selected_user_id,))

    if not user_info.empty:
        u = user_info.iloc[0]
        st.markdown(
            f'<div class="section-title">User Detail — {u["name"]}</div>',
            unsafe_allow_html=True
        )

        col_info, col_hist = st.columns([1, 2])

        with col_info:
            st.markdown(f"""
            <div class="detail-card">
                <div class="detail-label">Name</div>
                <div class="detail-value">{u['name']}</div>
                <div class="detail-label">Phone</div>
                <div class="detail-value">{u['phone'] or '—'}</div>
                <div class="detail-label">Email</div>
                <div class="detail-value">{u['email'] or '—'}</div>
                <div class="detail-label">Pipeline</div>
                <div class="detail-value">{u['pipeline']}</div>
                <div class="detail-label">Mobile Status</div>
                <div class="detail-value">{u['mobile_status']}</div>
                <div class="detail-label">Email Validity</div>
                <div class="detail-value">{u['email_validity']}</div>
                <div class="detail-label">Created At</div>
                <div class="detail-value">{str(u['created_at'])[:10]}</div>
            </div>
            """, unsafe_allow_html=True)

        with col_hist:
            st.markdown('<div class="section-title">PHR History (last 30)</div>', unsafe_allow_html=True)
            if phr_history.empty:
                st.info("No PHR history found for this user.")
            else:
                rows = ""
                for _, r in phr_history.iterrows():
                    rows += f"""<tr>
                        <td>{r['phr_sent_date']}</td>
                        <td>{r['phr_sent_time']}</td>
                        <td>{r['phr_service']}</td>
                        <td>{badge(r['status'])}</td>
                        <td>{r['failure_reason']}</td>
                        <td>{r['properties_sent_count']}</td>
                    </tr>"""
                st.markdown(f"""
                <div style="background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden;">
                <table class="phr-table">
                <thead><tr>
                    <th>Date</th><th>Time</th><th>Service</th>
                    <th>Status</th><th>Failure Reason</th><th>Properties</th>
                </tr></thead>
                <tbody>{rows}</tbody>
                </table>
                </div>
                """, unsafe_allow_html=True)

    st.divider()

# ── KPI Cards ─────────────────────────────────────────────────────────────────
kpi_total     = int(qry("SELECT COUNT(*) AS cnt FROM users").iloc[0]["cnt"])
kpi_scheduled = int(qry(
    "SELECT COUNT(*) AS cnt FROM phr_to_be_sent WHERE scheduled_date = CURRENT_DATE"
).iloc[0]["cnt"])

kpi_log = qry("""
    SELECT
        COUNT(*)                                              AS total,
        SUM(CASE WHEN status = 'sent'   THEN 1 ELSE 0 END)  AS sent,
        SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END)  AS failed
    FROM phr_log
    WHERE phr_sent_date BETWEEN %s AND %s
""", params=(from_date, today)).iloc[0]

log_total    = int(kpi_log["total"])
log_sent     = int(kpi_log["sent"])
log_failed   = int(kpi_log["failed"])
success_rate = f"{log_sent / log_total * 100:.1f}%" if log_total > 0 else "N/A"

c1, c2, c3, c4 = st.columns(4)
for col, label, value in [
    (c1, "Total Users",          kpi_total),
    (c2, "Scheduled Today",      kpi_scheduled),
    (c3, "Success Rate (7d)",    success_rate),
    (c4, "Failed Messages (7d)", log_failed),
]:
    col.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Analytics Charts ──────────────────────────────────────────────────────────
status_df = qry("""
    SELECT status::text AS status, COUNT(*) AS count
    FROM phr_log
    WHERE phr_sent_date BETWEEN %s AND %s
    GROUP BY status::text
""", params=(from_date, today))

pipeline_df = qry("""
    SELECT COALESCE(pipeline::text,'No Pipeline') AS pipeline, COUNT(*) AS count
    FROM users
    GROUP BY pipeline::text
    ORDER BY count DESC
""")

failure_df = qry("""
    SELECT COALESCE(failure_reason::text,'Unknown') AS reason, COUNT(*) AS count
    FROM phr_log
    WHERE status = 'failed' AND phr_sent_date BETWEEN %s AND %s
    GROUP BY failure_reason::text
    ORDER BY count DESC
""", params=(from_date, today))

ch1, ch2, ch3 = st.columns(3)

with ch1:
    st.markdown('<div class="section-title">Message Status (7d)</div>', unsafe_allow_html=True)
    if not status_df.empty:
        color_map = {"sent": "#10b981", "failed": "#ef4444", "skipped": "#9ca3af"}
        colors    = [color_map.get(s, "#6b7280") for s in status_df["status"]]
        fig = go.Figure(go.Pie(
            labels=status_df["status"],
            values=status_df["count"],
            hole=0.6,
            marker=dict(colors=colors),
            textinfo="label+percent"
        ))
        fig.update_layout(
            showlegend=False,
            margin=dict(t=0, b=0, l=0, r=0),
            height=260,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No activity in the last 7 days.")

with ch2:
    st.markdown('<div class="section-title">Users by Pipeline</div>', unsafe_allow_html=True)
    if not pipeline_df.empty:
        fig = px.bar(
            pipeline_df, x="count", y="pipeline", orientation="h",
            color_discrete_sequence=["#6366f1"]
        )
        fig.update_layout(
            xaxis_title="", yaxis_title="",
            margin=dict(t=0, b=0, l=0, r=0),
            height=260,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)"
        )
        fig.update_traces(marker_line_width=0)
        st.plotly_chart(fig, use_container_width=True)

with ch3:
    st.markdown('<div class="section-title">Failure Reasons (7d)</div>', unsafe_allow_html=True)
    if not failure_df.empty:
        fig = px.bar(
            failure_df, x="count", y="reason", orientation="h",
            color_discrete_sequence=["#f59e0b"]
        )
        fig.update_layout(
            xaxis_title="", yaxis_title="",
            margin=dict(t=0, b=0, l=0, r=0),
            height=260,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)"
        )
        fig.update_traces(marker_line_width=0)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No failures in the last 7 days.")

st.markdown("<br>", unsafe_allow_html=True)

# ── User Activity Table ───────────────────────────────────────────────────────
st.markdown('<div class="section-title">User Activity</div>', unsafe_allow_html=True)

activity_df = qry("""
    WITH last_log AS (
        SELECT DISTINCT ON (user_id)
            user_id,
            status::text                             AS last_status,
            COALESCE(failure_reason::text, '—')      AS failure_reason
        FROM phr_log
        ORDER BY user_id, phr_sent_date DESC, phr_sent_time DESC
    )
    SELECT
        u.id,
        u.name,
        COALESCE(u.phone, '—')                           AS phone,
        COALESCE(u.pipeline::text, 'No Pipeline')         AS pipeline,
        MAX(l.phr_sent_date)                              AS last_phr_sent_date,
        CASE WHEN COUNT(CASE WHEN l.phr_sent_date >= %s THEN 1 END) > 0
             THEN 'Yes' ELSE 'No' END                     AS phr_in_last_7_days,
        COALESCE(ll.last_status, '—')                     AS last_status,
        COALESCE(ll.failure_reason, '—')                  AS failure_reason
    FROM users u
    LEFT JOIN phr_log  l  ON u.id = l.user_id
    LEFT JOIN last_log ll ON u.id = ll.user_id
    GROUP BY u.id, u.name, u.phone, u.pipeline, ll.last_status, ll.failure_reason
    ORDER BY u.name
""", params=(from_date,))

# ── Filters ───────────────────────────────────────────────────────────────────
fc1, fc2, fc3 = st.columns([2, 2, 3])
with fc1:
    pipeline_opts = ["All"] + sorted(activity_df["pipeline"].unique().tolist())
    f_pipeline    = st.selectbox("Pipeline", pipeline_opts, key="f_pipeline")
with fc2:
    status_vals  = [s for s in activity_df["last_status"].unique() if s not in ("—", "nan")]
    status_opts  = ["All"] + sorted(status_vals)
    f_status     = st.selectbox("Status", status_opts, key="f_status")
with fc3:
    f_search = st.text_input("Search by name or phone", placeholder="Search...", key="f_search")

filtered = activity_df.copy()
if f_pipeline != "All":
    filtered = filtered[filtered["pipeline"] == f_pipeline]
if f_status != "All":
    filtered = filtered[filtered["last_status"] == f_status]
if f_search:
    mask = (
        filtered["name"].str.contains(f_search, case=False, na=False) |
        filtered["phone"].str.contains(f_search, case=False, na=False)
    )
    filtered = filtered[mask]

# ── Pagination ────────────────────────────────────────────────────────────────
if "page_size" not in st.session_state:
    st.session_state.page_size = 50

page_df = filtered.iloc[: st.session_state.page_size]

# ── Render table ──────────────────────────────────────────────────────────────
rows_html = ""
for _, r in page_df.iterrows():
    last_date = str(r["last_phr_sent_date"]) if pd.notna(r["last_phr_sent_date"]) else "—"
    phr_7     = (
        '<span style="color:#10b981;font-weight:600;">Yes</span>'
        if r["phr_in_last_7_days"] == "Yes"
        else '<span style="color:#9ca3af;">No</span>'
    )
    rows_html += f"""<tr>
        <td><strong>{r['name']}</strong></td>
        <td>{r['phone']}</td>
        <td>{r['pipeline']}</td>
        <td>{last_date}</td>
        <td>{phr_7}</td>
        <td>{badge(r['last_status'])}</td>
        <td>{r['failure_reason']}</td>
    </tr>"""

st.markdown(f"""
<div style="background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden;">
<table class="phr-table">
<thead><tr>
    <th>Name</th>
    <th>Phone</th>
    <th>Pipeline</th>
    <th>Last PHR Sent</th>
    <th>PHR in 7d</th>
    <th>Last Status</th>
    <th>Failure Reason</th>
</tr></thead>
<tbody>{rows_html}</tbody>
</table>
</div>
""", unsafe_allow_html=True)

st.caption(f"Showing {len(page_df)} of {len(filtered)} users")

if len(filtered) > st.session_state.page_size:
    if st.button("Show more"):
        st.session_state.page_size += 50
        st.rerun()
