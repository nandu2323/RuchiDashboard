import calendar
from datetime import datetime
from io import BytesIO
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_gsheets import GSheetsConnection

st.set_page_config(
    page_title="Ruchi Group — Sales & Target Performance Dashboard",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
        .main-header { font-size: 1.9rem; font-weight: 700; color: #1B365D; margin-bottom: 0.2rem; }
        .sub-header { font-size: 0.95rem; color: #5A6872; margin-bottom: 1.2rem; }
        div[data-testid="stMetric"] { background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 12px 16px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# 1. Password Gate
if "authenticated" not in st.session_state:
  st.session_state.authenticated = False

if not st.session_state.authenticated:
  st.markdown(
      '<div class="main-header">Ruchi Group — Sales & Target Performance'
      " Dashboard</div>",
      unsafe_allow_html=True,
  )
  pwd = st.text_input("Access Password", type="password")
  if st.button("Unlock Dashboard", type="primary"):
    if pwd == st.secrets.get("app_password", ""):
      st.session_state.authenticated = True
      st.rerun()
    else:
      st.error("Incorrect password.")
  st.stop()

# 2. Load & Clean Google Sheet Data
st.markdown(
    '<div class="main-header">Ruchi Group — Sales & Target Performance'
    " Dashboard</div>",
    unsafe_allow_html=True,
)

conn = st.connection("gsheets", type=GSheetsConnection)

with st.spinner("Syncing live data from Google Sheets..."):
  raw_df = conn.read(worksheet="MasterData", ttl="5m")

if raw_df is None or raw_df.dropna(how="all").empty:
  st.warning("The 'MasterData' tab in your Google Sheet is currently empty.")
  st.stop()

df = raw_df.dropna(how="all").copy()
df.columns = [str(c).strip() for c in df.columns]

col_map = {}
for col in df.columns:
  low = col.lower().replace("_", " ").strip()
  if low in ["date", "bill date", "invoice date", "txn date", "dt", "month"]:
    col_map[col] = "Date"
  elif low in ["entity", "company", "branch", "division", "unit"]:
    col_map[col] = "Entity"
  elif low in ["rep", "sales rep", "representative", "salesperson", "executive"]:
    col_map[col] = "REP"
  elif low in ["outlet", "party", "customer", "client", "party name", "customer name"]:
    col_map[col] = "Outlet"
  elif low in ["sales", "actual", "actual sales", "amount", "net sales", "revenue", "total", "value"]:
    col_map[col] = "Sales"
  elif low in ["target", "monthly target", "sales target", "budget"]:
    col_map[col] = "Target"
  elif "qty" in low or "quantity" in low or "meters" in low:
    col_map[col] = "Qty"

df = df.rename(columns=col_map)

if "Date" not in df.columns:
  st.error(f"Could not find a Date column. Columns found: {list(df.columns)}")
  st.dataframe(raw_df.head(5))
  st.stop()

s_date = df["Date"].astype(str).str.strip()
df["Date"] = pd.to_datetime(s_date, format="%Y-%m-%d", errors="coerce").fillna(
    pd.to_datetime(s_date, dayfirst=True, errors="coerce")
)
df = df.dropna(subset=["Date"])

if df.empty:
  st.error("No valid dates found in the Date column. Preview of raw rows:")
  st.dataframe(raw_df.head(5))
  st.stop()

for col_name, fallback in [("Entity", "Ruchi Group"), ("REP", "Unassigned"), ("Outlet", "General")]:
  df[col_name] = df[col_name].fillna(fallback).astype(str).str.strip() if col_name in df.columns else fallback

for num_col in ["Sales", "Target", "Qty"]:
  if num_col in df.columns:
    cleaned = df[num_col].astype(str).str.replace(",", "", regex=False).str.replace("₹", "", regex=False).str.strip()
    df[num_col] = pd.to_numeric(cleaned, errors="coerce").fillna(0.0)
  else:
    df[num_col] = 0.0

df["YearMonth"] = df["Date"].dt.strftime("%Y-%m")

# 3. Sidebar Controls
available_months = sorted(df["YearMonth"].unique().tolist(), reverse=True)
with st.sidebar:
  st.subheader("Data Sync & Filters")
  if st.button("🔄 Sync Latest Sheet Now", use_container_width=True, type="primary"):
    st.cache_data.clear()
    st.rerun()
  st.caption(f"Last synced: {datetime.now().strftime('%d %b %Y, %I:%M %p')}")
  st.divider()
  selected_month = st.selectbox("Review Month", available_months, index=0)
  selected_entity = st.selectbox("Entity / Unit", ["All Entities"] + sorted(df["Entity"].unique().tolist()))
  selected_rep = st.selectbox("Sales REP", ["All REPs"] + sorted(df["REP"].unique().tolist()))

hist_df = df.copy()
if selected_entity != "All Entities":
  hist_df = hist_df[hist_df["Entity"] == selected_entity]
if selected_rep != "All REPs":
  hist_df = hist_df[hist_df["REP"] == selected_rep]

month_df = hist_df[hist_df["YearMonth"] == selected_month].copy()

# 4. Pro-Rata & KPI Math
sel_year, sel_month_num = map(int, str(selected_month).split("-"))
days_in_month = calendar.monthrange(sel_year, sel_month_num)[1]
now = datetime.now()
elapsed_days = (
    days_in_month
    if (sel_year, sel_month_num) < (now.year, now.month)
    else max(1, min(int(month_df["Date"].dt.day.max()) if not month_df.empty else now.day, days_in_month))
)
pro_rata_ratio = elapsed_days / days_in_month
actual_sales = month_df["Sales"].sum()

if month_df["Target"].sum() > 0:
  uniq_t = month_df.groupby(["Entity", "REP"])["Target"].max().sum()
  tot_t = month_df["Target"].sum()
  monthly_target = uniq_t if tot_t > uniq_t * 1.5 else tot_t
else:
  monthly_target = 0.0

pro_rata_target = monthly_target * pro_rata_ratio
overall_ach = (actual_sales / monthly_target * 100) if monthly_target > 0 else 0.0
pace_ach = (actual_sales / pro_rata_target * 100) if pro_rata_target > 0 else 0.0
daily_rr = actual_sales / elapsed_days if elapsed_days > 0 else 0.0
rem_days = max(0, days_in_month - elapsed_days)
req_rr = max(0.0, monthly_target - actual_sales) / rem_days if rem_days > 0 else 0.0

st.markdown(
    f'<div class="sub-header">Period: <b>{selected_month}</b> | Entity: <b>{selected_entity}</b> | '
    f'REP: <b>{selected_rep}</b> | Day <b>{elapsed_days}/{days_in_month}</b> ({pro_rata_ratio*100:.1f}% elapsed)</div>',
    unsafe_allow_html=True,
)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Actual Sales (MTD)", f"₹{actual_sales:,.0f}")
k2.metric("Monthly Target", f"₹{monthly_target:,.0f}", f"{overall_ach:.1f}% Achieved")
k3.metric("Pro-Rata Target", f"₹{pro_rata_target:,.0f}", f"{pace_ach - 100:+.1f}% vs Pace")
k4.metric("Daily Run Rate", f"₹{daily_rr:,.0f}/day")
k5.metric("Required Run Rate", f"₹{req_rr:,.0f}/day" if rem_days > 0 else "Closed", f"{rem_days} days left", delta_color="off")

st.divider()

# 5. Tabs
t1, t2, t3, t4, t5 = st.tabs([
    "📈 Daily Pace",
    "🏢 Entity Breakdown",
    "👤 REP Performance",
    "📊 18-Month & Outlet Median",
    "📋 Ledger & Excel Export",
])

with t1:
  c1, c2 = st.columns([3, 2])
  with c1:
    daily_s = month_df.groupby("Date", as_index=False)["Sales"].sum().sort_values("Date")
    pace_df = pd.DataFrame({"Date": pd.date_range(f"{selected_month}-01", periods=days_in_month, freq="D")})
    pace_df = pace_df.merge(daily_s, on="Date", how="left").fillna({"Sales": 0.0})
    pace_df["CumActual"] = pace_df["Sales"].cumsum()
    pace_df.loc[pace_df["Date"].dt.day > elapsed_days, "CumActual"] = np.nan
    pace_df["TargetPace"] = np.linspace(monthly_target / days_in_month, monthly_target, days_in_month)

    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(x=pace_df["Date"], y=pace_df["CumActual"], mode="lines+markers", name="Cumulative Sales"))
    if monthly_target > 0:
      fig1.add_trace(go.Scatter(x=pace_df["Date"], y=pace_df["TargetPace"], mode="lines", name="Target Pace", line=dict(dash="dash")))
    fig1.update_layout(title="Cumulative Sales vs. Target Pace", height=360, hovermode="x unified")
    st.plotly_chart(fig1, use_container_width=True)
  with c2:
    fig2 = px.bar(daily_s, x="Date", y="Sales", title="Daily Sales")
    fig2.update_layout(height=360)
    st.plotly_chart(fig2, use_container_width=True)

with t2:
  ent_grp = month_df.groupby("Entity", as_index=False).agg(Actual_Sales=("Sales", "sum"), Monthly_Target=("Target", "max"), Median_Sale=("Sales", "median"))
  ent_grp["Pro_Rata_Target"] = ent_grp["Monthly_Target"] * pro_rata_ratio
  ent_grp["Achievement_%"] = np.where(ent_grp["Monthly_Target"] > 0, ent_grp["Actual_Sales"] / ent_grp["Monthly_Target"] * 100, 0.0)
  st.dataframe(ent_grp.style.format({"Actual_Sales": "₹{:,.0f}", "Monthly_Target": "₹{:,.0f}", "Pro_Rata_Target": "₹{:,.0f}", "Median_Sale": "₹{:,.0f}", "Achievement_%": "{:.1f}%"}), use_container_width=True, hide_index=True)

with t3:
  rep_grp = month_df.groupby(["REP", "Entity"], as_index=False).agg(Actual_Sales=("Sales", "sum"), Monthly_Target=("Target", "max"), Bills=("Sales", "count"), Median_Ticket=("Sales", "median")).sort_values("Actual_Sales", ascending=False)
  rep_grp["Pro_Rata_Target"] = rep_grp["Monthly_Target"] * pro_rata_ratio
  rep_grp["Pace_%"] = np.where(rep_grp["Pro_Rata_Target"] > 0, rep_grp["Actual_Sales"] / rep_grp["Pro_Rata_Target"] * 100, 0.0)
  st.plotly_chart(px.bar(rep_grp, x="REP", y=["Actual_Sales", "Pro_Rata_Target"], barmode="group", title="REP Actual vs. Pro-Rata Target"), use_container_width=True)
  st.dataframe(rep_grp.style.format({"Actual_Sales": "₹{:,.0f}", "Monthly_Target": "₹{:,.0f}", "Pro_Rata_Target": "₹{:,.0f}", "Median_Ticket": "₹{:,.0f}", "Pace_%": "{:.1f}%"}), use_container_width=True, hide_index=True)

with t4:
  tot_m = sel_year * 12 + (sel_month_num - 1) - 17
  cy, cm = divmod(tot_m, 12)
  trend_df = hist_df[hist_df["YearMonth"] >= f"{cy:04d}-{cm + 1:02d}"].copy()
  m_hist = trend_df.groupby("YearMonth", as_index=False)["Sales"].sum().sort_values("YearMonth")
  st.plotly_chart(px.bar(m_hist, x="YearMonth", y="Sales", title="18-Month Sales History"), use_container_width=True)

  out_m = trend_df.groupby(["Outlet", "YearMonth"], as_index=False)["Sales"].sum()
  out_stats = out_m.groupby("Outlet", as_index=False).agg(Months_Active=("YearMonth", "nunique"), Historical_Median=("Sales", "median"), Total_18M=("Sales", "sum"))
  curr_out = month_df.groupby("Outlet", as_index=False)["Sales"].sum().rename(columns={"Sales": "Selected_Month"})
  out_sum = out_stats.merge(curr_out, on="Outlet", how="left").fillna({"Selected_Month": 0.0})
  out_sum["Trend"] = np.where(out_sum["Selected_Month"] >= out_sum["Historical_Median"], "🟢 Above Median", "🔴 Below Median")
  st.dataframe(out_sum.sort_values("Selected_Month", ascending=False).style.format({"Selected_Month": "₹{:,.0f}", "Historical_Median": "₹{:,.0f}", "Total_18M": "₹{:,.0f}"}), use_container_width=True, hide_index=True)

with t5:
  buf = BytesIO()
  with pd.ExcelWriter(buf, engine="openpyxl") as writer:
    month_df.drop(columns=["YearMonth"], errors="ignore").to_excel(writer, index=False, sheet_name="Ledger")
    ent_grp.to_excel(writer, index=False, sheet_name="Entities")
    rep_grp.to_excel(writer, index=False, sheet_name="REPs")
  st.download_button("📥 Download Excel Report (.xlsx)", data=buf.getvalue(), file_name=f"Ruchi_Sales_{selected_month}.xlsx", type="primary")
  st.dataframe(month_df[["Date", "Entity", "REP", "Outlet", "Sales", "Target", "Qty"]].sort_values("Date", ascending=False), use_container_width=True, hide_index=True)
