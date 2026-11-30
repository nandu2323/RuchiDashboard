import calendar
from datetime import datetime
from io import BytesIO
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_gsheets import GSheetsConnection

# -----------------------------------------------------------------------------
# 1. Page Configuration & Styling
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Ruchi Group — Sales & Target Performance Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .main-header {
            font-size: 2rem;
            font-weight: 700;
            color: #1B365D;
            margin-bottom: 0.2rem;
        }
        .sub-header {
            font-size: 0.95rem;
            color: #5A6872;
            margin-bottom: 1.5rem;
        }
        div[data-testid="stMetric"] {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 14px 18px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# 2. Password Protection (Uses st.secrets["app_password"])
# -----------------------------------------------------------------------------
if "authenticated" not in st.session_state:
  st.session_state.authenticated = False

if not st.session_state.authenticated:
  st.markdown(
      '<div class="main-header">Ruchi Group — Sales & Target Performance'
      " Dashboard</div>",
      unsafe_allow_html=True,
  )
  st.info("Please enter the dashboard access password to view live data.")
  pwd = st.text_input("Access Password", type="password")
  if st.button("Unlock Dashboard", type="primary"):
    if pwd == st.secrets.get("app_password", ""):
      st.session_state.authenticated = True
      st.rerun()
    else:
      st.error("Incorrect password. Please try again.")
  st.stop()

# -----------------------------------------------------------------------------
# 3. Live Google Sheets Data Connection & Normalization
# -----------------------------------------------------------------------------
conn = st.connection("gsheets", type=GSheetsConnection)


def standardize_dataframe(raw_df: pd.DataFrame) -> pd.DataFrame:
  """Cleans column headers, dates, numeric values, and optional dimensions."""
  df = raw_df.dropna(how="all").copy()
  df.columns = [str(c).strip() for c in df.columns]

  # Map flexible column names to canonical fields
  col_map = {}
  for col in df.columns:
    low = col.lower()
    if low in ["date", "bill date", "invoice date", "txn date"]:
      col_map[col] = "Date"
    elif low in ["entity", "company", "branch", "division", "unit"]:
      col_map[col] = "Entity"
    elif low in [
        "rep",
        "sales rep",
        "representative",
        "salesperson",
        "executive",
    ]:
      col_map[col] = "REP"
    elif low in [
        "outlet",
        "party",
        "customer",
        "client",
        "party name",
        "customer name",
    ]:
      col_map[col] = "Outlet"
    elif low in [
        "sales",
        "actual",
        "actual sales",
        "amount",
        "net sales",
        "revenue",
    ]:
      col_map[col] = "Sales"
    elif low in ["target", "monthly target", "sales target", "budget"]:
      col_map[col] = "Target"
    elif "qty" in low or "quantity" in low or "meters" in low:
      col_map[col] = "Qty"

  df = df.rename(columns=col_map)

  # Ensure required columns exist with sensible defaults if omitted in sheet
  if "Date" not in df.columns:
    st.error(
        "Your Google Sheet must contain a 'Date' column. Found columns:"
        f" {list(df.columns)}"
    )
    st.stop()

  df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
  df = df.dropna(subset=["Date"])

  for default_col, fallback_val in [
      ("Entity", "Ruchi Group"),
      ("REP", "Unassigned"),
      ("Outlet", "General"),
  ]:
    if default_col not in df.columns:
      df[default_col] = fallback_val
    else:
      df[default_col] = (
          df[default_col].fillna(fallback_val).astype(str).str.strip()
      )

  for num_col in ["Sales", "Target", "Qty"]:
    if num_col in df.columns:
      df[num_col] = (
          df[num_col]
          .astype(str)
          .str.replace(",", "", regex=False)
          .str.replace("₹", "", regex=False)
          .str.strip()
      )
      df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0.0)
    else:
      df[num_col] = 0.0

  df["YearMonth"] = df["Date"].dt.to_period("M").astype(str)
  df["MonthStart"] = df["Date"].dt.to_period("M").dt.to_timestamp()
  return df


def load_live_data(worksheet_name: str = "MasterData") -> pd.DataFrame:
  # ttl="5m" refreshes automatically every 5 minutes; manual button clears cache immediately
  raw = conn.read(worksheet=worksheet_name, ttl="5m")
  return standardize_dataframe(raw)


# -----------------------------------------------------------------------------
# 4. Sidebar Controls (Sync, Filters & Excel Export)
# -----------------------------------------------------------------------------
with st.sidebar:
  st.image(
      "https://img.icons8.com/fluency/96/combo-chart.png", width=48
  )
  st.subheader("Data Sync & Controls")

  if st.button(
      "🔄 Sync Latest Sheet Now", use_container_width=True, type="primary"
  ):
    st.cache_data.clear()
    st.rerun()

  st.caption(
      f"Auto-syncs every 5 mins • Last loaded: {datetime.now().strftime('%d %b %Y, %I:%M %p')}"
  )
  st.divider()

df = load_live_data(worksheet_name="MasterData")

available_months = sorted(df["YearMonth"].unique(), reverse=True)
entities = ["All Entities"] + sorted(df["Entity"].unique().tolist())
reps = ["All REPs"] + sorted(df["REP"].unique().tolist())

with st.sidebar:
  st.subheader("Filters")
  selected_month = st.selectbox("Review Month", available_months, index=0)
  selected_entity = st.selectbox("Entity / Unit", entities, index=0)
  selected_rep = st.selectbox("Sales Representative (REP)", reps, index=0)

# Apply entity & REP filters across full history (needed for 18-month trends)
hist_df = df.copy()
if selected_entity != "All Entities":
  hist_df = hist_df[hist_df["Entity"] == selected_entity]
if selected_rep != "All REPs":
  hist_df = hist_df[hist_df["REP"] == selected_rep]

month_df = hist_df[hist_df["YearMonth"] == selected_month].copy()

# -----------------------------------------------------------------------------
# 5. Pro-Rata Target & KPI Calculations
# -----------------------------------------------------------------------------
sel_year, sel_month_num = map(int, selected_month.split("-"))
days_in_month = calendar.monthrange(sel_year, sel_month_num)[1]

if not month_df.empty:
  latest_data_day = int(month_df["Date"].dt.day.max())
else:
  latest_data_day = datetime.now().day

# If reviewing a past completed month, elapsed days = full month
now = datetime.now()
if (sel_year, sel_month_num) < (now.year, now.month):
  elapsed_days = days_in_month
else:
  elapsed_days = max(1, min(latest_data_day, days_in_month))

pro_rata_ratio = elapsed_days / days_in_month

actual_sales = month_df["Sales"].sum()

# Handle monthly target whether entered per row or once per Entity/REP/Month
if month_df["Target"].sum() > 0:
  # Check if Target is repeated across daily rows for the same Entity/REP
  unique_targets = (
      month_df.groupby(["Entity", "REP"])["Target"].max().sum()
  )
  total_row_targets = month_df["Target"].sum()
  monthly_target = (
      unique_targets
      if total_row_targets > unique_targets * 1.5
      else total_row_targets
  )
else:
  monthly_target = 0.0

pro_rata_target = monthly_target * pro_rata_ratio
overall_ach_pct = (
    (actual_sales / monthly_target * 100) if monthly_target > 0 else 0.0
)
prorata_ach_pct = (
    (actual_sales / pro_rata_target * 100) if pro_rata_target > 0 else 0.0
)
daily_run_rate = actual_sales / elapsed_days if elapsed_days > 0 else 0.0
remaining_days = max(0, days_in_month - elapsed_days)
required_daily_run_rate = (
    max(0.0, monthly_target - actual_sales) / remaining_days
    if remaining_days > 0
    else 0.0
)

# -----------------------------------------------------------------------------
# 6. Header & Top KPI Row
# -----------------------------------------------------------------------------
st.markdown(
    '<div class="main-header">Ruchi Group — Sales & Target Performance'
    " Dashboard</div>",
    unsafe_allow_html=True,
)
st.markdown(
    f'<div class="sub-header">Period: <b>{selected_month}</b> | Entity:'
    f" <b>{selected_entity}</b> | REP: <b>{selected_rep}</b> | Day"
    f" <b>{elapsed_days}</b> of <b>{days_in_month}</b>"
    f" ({pro_rata_ratio*100:.1f}% month elapsed)</div>",
    unsafe_allow_html=True,
)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Actual Sales (MTD)", f"₹{actual_sales:,.0f}")
k2.metric(
    "Monthly Target",
    f"₹{monthly_target:,.0f}",
    f"{overall_ach_pct:.1f}% Achieved",
)
k3.metric(
    "Pro-Rata Target (Till Date)",
    f"₹{pro_rata_target:,.0f}",
    f"{prorata_ach_pct - 100:+.1f}% vs Pace",
)
k4.metric("Current Daily Run Rate", f"₹{daily_run_rate:,.0f} / day")
k5.metric(
    "Required Daily Run Rate",
    f"₹{required_daily_run_rate:,.0f} / day"
    if remaining_days > 0
    else "Month Closed",
    f"{remaining_days} days left",
    delta_color="off",
)

st.divider()

# -----------------------------------------------------------------------------
# 7. Dashboard Tabs
# -----------------------------------------------------------------------------
tab_summary, tab_entity, tab_rep, tab_trends, tab_ledger = st.tabs([
    "📈 Executive Summary & Daily Pace",
    "🏢 Entity-Wise Breakdown",
    "👤 REP-Wise Performance",
    "📊 18-Month Trends & Outlet Median",
    "📋 Daily Ledger & Excel Export",
])

# --- TAB 1: Executive Summary & Daily Pace ---
with tab_summary:
  col_left, col_right = st.columns([3, 2])

  with col_left:
    st.subheader("Daily Cumulative Sales vs. Pro-Rata Target Pace")
    if not month_df.empty:
      daily_series = (
          month_df.groupby("Date", as_index=False)["Sales"]
          .sum()
          .sort_values("Date")
      )
      all_dates = pd.date_range(
          start=f"{selected_month}-01", periods=days_in_month, freq="D"
      )
      pace_df = pd.DataFrame({"Date": all_dates})
      pace_df = pace_df.merge(daily_series, on="Date", how="left").fillna(
          {"Sales": 0.0}
      )
      pace_df["Cumulative Actual"] = pace_df["Sales"].cumsum()
      # Mask future dates beyond elapsed_days so cumulative line stops cleanly
      pace_df.loc[pace_df["Date"].dt.day > elapsed_days, "Cumulative Actual"] = (
          np.nan
      )
      pace_df["Target Pace"] = np.linspace(
          monthly_target / days_in_month, monthly_target, days_in_month
      )

      fig_pace = go.Figure()
      fig_pace.add_trace(
          go.Scatter(
              x=pace_df["Date"],
              y=pace_df["Cumulative Actual"],
              mode="lines+markers",
              name="Cumulative Actual Sales",
              line=dict(color="#1B365D", width=3),
          )
      )
      if monthly_target > 0:
        fig_pace.add_trace(
            go.Scatter(
                x=pace_df["Date"],
                y=pace_df["Target Pace"],
                mode="lines",
                name="Linear Target Pace",
                line=dict(color="#E67E22", width=2, dash="dash"),
            )
        )
      fig_pace.update_layout(
          height=380,
          margin=dict(l=10, r=10, t=20, b=10),
          yaxis_title="Sales (₹)",
          hovermode="x unified",
      )
      st.plotly_chart(fig_pace, use_container_width=True)
    else:
      st.warning("No sales entries recorded for this period.")

  with col_right:
    st.subheader("Daily Sales Distribution")
    if not month_df.empty:
      daily_bar = (
          month_df.groupby("Date", as_index=False)["Sales"]
          .sum()
          .sort_values("Date")
      )
      fig_bar = px.bar(
          daily_bar,
          x="Date",
          y="Sales",
          color_discrete_sequence=["#2E86C1"],
      )
      if monthly_target > 0:
        fig_bar.add_hline(
            y=monthly_target / days_in_month,
            line_dash="dot",
            line_color="#C0392B",
            annotation_text="Daily Target",
        )
      fig_bar.update_layout(
          height=380,
          margin=dict(l=10, r=10, t=20, b=10),
          yaxis_title="Daily Sales (₹)",
      )
      st.plotly_chart(fig_bar, use_container_width=True)

# --- TAB 2: Entity-Wise Breakdown ---
with tab_entity:
  st.subheader(f"Entity Performance — {selected_month}")
  if not month_df.empty:
    ent_grp = (
        month_df.groupby("Entity", as_index=False)
        .agg(
            Actual_Sales=("Sales", "sum"),
            Monthly_Target=("Target", "max"),
            Active_Days=("Date", "nunique"),
            Median_Daily_Sale=("Sales", "median"),
        )
        .sort_values("Actual_Sales", ascending=False)
    )
    ent_grp["Pro_Rata_Target"] = ent_grp["Monthly_Target"] * pro_rata_ratio
    ent_grp["Achievement_%"] = np.where(
        ent_grp["Monthly_Target"] > 0,
        ent_grp["Actual_Sales"] / ent_grp["Monthly_Target"] * 100,
        0.0,
    )
    ent_grp["Pro_Rata_Pace_%"] = np.where(
        ent_grp["Pro_Rata_Target"] > 0,
        ent_grp["Actual_Sales"] / ent_grp["Pro_Rata_Target"] * 100,
        0.0,
    )

    c1, c2 = st.columns([2, 3])
    with c1:
      fig_ent = px.pie(
          ent_grp,
          names="Entity",
          values="Actual_Sales",
          hole=0.45,
          title="Revenue Share by Entity",
      )
      st.plotly_chart(fig_ent, use_container_width=True)
    with c2:
      st.dataframe(
          ent_grp.style.format({
              "Actual_Sales": "₹{:,.0f}",
              "Monthly_Target": "₹{:,.0f}",
              "Pro_Rata_Target": "₹{:,.0f}",
              "Median_Daily_Sale": "₹{:,.0f}",
              "Achievement_%": "{:.1f}%",
              "Pro_Rata_Pace_%": "{:.1f}%",
          }),
          use_container_width=True,
          hide_index=True,
      )
  else:
    st.info("No entity records available for the selected filters.")

# --- TAB 3: REP-Wise Performance ---
with tab_rep:
  st.subheader(f"Sales Representative (REP) Leaderboard — {selected_month}")
  if not month_df.empty:
    rep_grp = (
        month_df.groupby(["REP", "Entity"], as_index=False)
        .agg(
            Actual_Sales=("Sales", "sum"),
            Monthly_Target=("Target", "max"),
            Bills_Count=("Sales", "count"),
            Median_Ticket=("Sales", "median"),
        )
        .sort_values("Actual_Sales", ascending=False)
    )
    rep_grp["Pro_Rata_Target"] = rep_grp["Monthly_Target"] * pro_rata_ratio
    rep_grp["Target_Ach_%"] = np.where(
        rep_grp["Monthly_Target"] > 0,
        rep_grp["Actual_Sales"] / rep_grp["Monthly_Target"] * 100,
        0.0,
    )
    rep_grp["Pace_%"] = np.where(
        rep_grp["Pro_Rata_Target"] > 0,
