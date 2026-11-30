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


def parse_flexible_dates(series: pd.Series) -> pd.Series:
  """Handles DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD, and standard sheet dates safely."""
  s = series.astype(str).str.strip()
  parsed_iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
  parsed_dayfirst = pd.to_datetime(s, dayfirst=True, errors="coerce")
  return parsed_iso.fillna(parsed_dayfirst)


def standardize_dataframe(raw_df: pd.DataFrame) -> pd.DataFrame:
  df = raw_df.dropna(how="all").copy()
  df.columns = [str(c).strip() for c in df.columns]

  col_map = {}
  for col in df.columns:
    low = col.lower().replace("_", " ").strip()
    if low in ["date", "bill date", "invoice date", "txn date", "dt", "month"]:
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
        "total",
        "value",
    ]:
      col_map[col] = "Sales"
    elif low in ["target", "monthly target", "sales target", "budget"]:
      col_map[col] = "Target"
    elif "qty" in low or "quantity" in low or "meters" in low:
      col_map[col] = "Qty"

  df = df.rename(columns=col_map)

  if "Date" not in df.columns:
    st.error(
        f"No 'Date' column found in MasterData. Columns detected: {list(df.columns)}"
    )
    st.dataframe(raw_df.head(5))
    st.stop()

  df["Date"] = parse_flexible_dates(df["Date"])
  df = df.dropna(subset=["Date"])

  if df.empty:
    st.error(
        "Found a 'Date' column, but none of the rows could be parsed as valid"
        " dates. Please check the date format in your Google Sheet (e.g.,"
        " DD/MM/YYYY or YYYY-MM-DD)."
    )
    st.dataframe(raw_df.head(5))
    st.stop()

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

  df["YearMonth"] = df["Date"].dt.strftime("%Y-%m")
  return df


def load_live_data(worksheet_name: str = "MasterData") -> pd.DataFrame:
  raw = conn.read(worksheet=worksheet_name, ttl="5m")
  return standardize_dataframe(raw)


# -----------------------------------------------------------------------------
# 4. Sidebar Controls (Sync & Filters)
# -----------------------------------------------------------------------------
with st.sidebar:
  st.subheader("Data Sync & Controls")
  if st.button(
      "🔄 Sync Latest Sheet Now", use_container_width=True, type="primary"
  ):
    st.cache_data.clear()
    st.rerun()

  st.caption(
      "Auto-syncs every 5 mins • Last loaded:"
      f" {datetime.now().strftime('%d %b %Y, %I:%M %p')}"
  )
  st.divider()

df = load_live_data(worksheet_name="MasterData")

available_months = sorted(df["YearMonth"].dropna().unique().tolist(), reverse=True)
if not available_months:
  st.warning("No valid monthly periods found in MasterData.")
  st.stop()

entities = ["All Entities"] + sorted(df["Entity"].unique().tolist())
reps = ["All REPs"] + sorted(df["REP"].unique().tolist())

with st.sidebar:
  st.subheader("Filters")
  selected_month = st.selectbox("Review Month", available_months, index=0)
  selected_entity = st.selectbox("Entity / Unit", entities, index=0)
  selected_rep = st.selectbox("Sales Representative (REP)", reps, index=0)

hist_df = df.copy()
if selected_entity != "All Entities":
  hist_df = hist_df[hist_df["Entity"] == selected_entity]
if selected_rep != "All REPs":
  hist_df = hist_df[hist_df["REP"] == selected_rep]

month_df = hist_df[hist_df["YearMonth"] == selected_month].copy()

# -----------------------------------------------------------------------------
# 5. Pro-Rata Target & KPI Calculations
# -----------------------------------------------------------------------------
sel_year, sel_month_num = map(int, str(selected_month).split("-"))
days_in_month = calendar.monthrange(sel_year, sel_month_num)[1]

if not month_df.empty:
  latest_data_day = int(month_df["Date"].dt.day.max())
else:
  latest_data_
