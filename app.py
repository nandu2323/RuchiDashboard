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
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        .main-header {
            font-size: 1.95rem;
            font-weight: 700;
            color: #1B365D;
            margin-bottom: 0.15rem;
        }
        .sub-header {
            font-size: 0.95rem;
            color: #5A6872;
            margin-bottom: 1.2rem;
        }
        div[data-testid="stMetric"] {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 14px 16px;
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
# 3. Live Google Sheets Multi-Tab Loader
# -----------------------------------------------------------------------------
st.markdown(
    '<div class="main-header">Ruchi Group — Sales & Target Performance'
    " Dashboard</div>",
    unsafe_allow_html=True,
)

conn = st.connection("gsheets", type=GSheetsConnection)


def parse_dates_clean(series: pd.Series) -> pd.Series:
  s = series.astype(str).str.strip()
  iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
  dayfirst = pd.to_datetime(s, dayfirst=True, errors="coerce")
  return iso.fillna(dayfirst)


def clean_numeric(series: pd.Series) -> pd.Series:
  cleaned = (
      series.astype(str)
      .str.replace(",", "", regex=False)
      .str.replace("₹", "", regex=False)
      .str.strip()
  )
  return pd.to_numeric(cleaned, errors="coerce")


@st.cache_data(ttl=300, show_spinner=False)
def load_all_sheets():
  # 1. Read Target Master tab
  tm_raw = conn.read(worksheet="Target Master", ttl=300)
  tm = tm_raw.dropna(how="all").copy()
  tm.columns = [str(c).strip() for c in tm.columns]

  tm["Date"] = parse_dates_clean(tm["Date"])
  tm = tm.dropna(subset=["Date"])
  tm["YearMonth"] = tm["Date"].dt.strftime("%Y-%m")
  tm["MonthLabel"] = tm["Date"].dt.strftime("%B %Y")
  tm["Unit Name"] = tm["Unit Name"].astype(str).str.strip()
  tm["Sales Target"] = clean_numeric(tm["Sales Target"]).fillna(0.0)
  tm["Unit Target"] = (
      clean_numeric(tm["Unit Target"]) if "Unit Target" in tm.columns else np.nan
  )

  # 2. Read each Unit tab listed in Target Master
  # Note: 'Chemicoat Chennai ' has a trailing space in the Google Sheet tab name
  tab_aliases = {
      "Chemicoat Chennai": ["Chemicoat Chennai ", "Chemicoat Chennai"],
  }

  unit_frames = []
  missing_tabs = []

  for unit in tm["Unit Name"].unique():
    candidates = tab_aliases.get(unit, [unit, f"{unit} "])
    df_u = None
    for tab_name in candidates:
      try:
        df_u = conn.read(worksheet=tab_name, ttl=300)
        if df_u is not None and not df_u.dropna(how="all").empty:
          break
      except Exception:
        continue

    if df_u is None or df_u.dropna(how="all").empty:
      missing_tabs.append(unit)
      continue

    df_u = df_u.dropna(how="all").copy()
    df_u.columns = [str(c).strip() for c in df_u.columns]

    if "Date" not in df_u.columns:
      missing_tabs.append(f"{unit} (no Date col)")
      continue

    # Drops sub-header rows like 'BOPP (Sq.Mtrs)' where Date is NaT
    df_u["Date"] = parse_dates_clean(df_u["Date"])
    df_u = df_u.dropna(subset=["Date"]).copy()

    # Handle 'Sales Value' (Ruchi Packaging, Ammaa Traders) vs 'Sales' (all others)
    sales_col = None
    for candidate_col in ["Sales Value", "Sales", "Sale Value"]:
      if candidate_col in df_u.columns:
        sales_col = candidate_col
        break

    if sales_col is None:
      missing_tabs.append(f"{unit} (no Sales col)")
      continue

    df_u["Sales_INR"] = clean_numeric(df_u[sales_col]).fillna(0.0)
    df_u["Sales_Units"] = (
        clean_numeric(df_u["Sales Unit"]).fillna(0.0)
        if "Sales Unit" in df_u.columns
        else 0.0
    )
    df_u["Unit Name"] = unit
    df_u["YearMonth"] = df_u["Date"].dt.strftime("%Y-%m")
    df_u["Day"] = df_u["Date"].dt.day

    unit_frames.append(
        df_u[["Date", "YearMonth", "Day", "Unit Name", "Sales_INR", "Sales_Units"]]
    )

  sales_df = (
      pd.concat(unit_frames, ignore_index=True)
      if unit_frames
      else pd.DataFrame(
          columns=["Date", "YearMonth", "Day", "Unit Name", "Sales_INR", "Sales_Units"]
      )
  )
  return tm, sales_df, missing_tabs


with st.spinner("Syncing Target Master & all Unit tabs from Google Sheets..."):
  tm_df, sales_df, missing_tabs = load_all_sheets()

if tm_df.empty:
  st.error("No valid target rows found in the 'Target Master' tab.")
  st.stop()

if missing_tabs:
  st.warning(f"Note — Could not read tabs for: {', '.join(missing_tabs)}")

# -----------------------------------------------------------------------------
# 4. Top Filter Bar (Month Dropdown, Cut-Off Day Selector, Refresh)
# -----------------------------------------------------------------------------
month_options_df = (
    tm_df[["YearMonth", "MonthLabel"]]
    .drop_duplicates()
    .sort_values("YearMonth", ascending=False)
)
month_map = dict(zip(month_options_df["MonthLabel"], month_options_df["YearMonth"]))
month_labels = list(month_map.keys())

f1, f2, f3, f4 = st.columns([2, 2, 2, 1.2])

with f1:
  selected_month_label = st.selectbox("Select Month", month_labels, index=0)
  selected_ym = month_map[selected_month_label]

sel_year, sel_month_num = map(int, selected_ym.split("-"))
days_in_month = calendar.monthrange(sel_year, sel_month_num)[1]

# Default cut-off day: today's day if inside selected month, else latest date with non-zero sales (or days_in_month)
now = datetime.now()
month_sales_all = sales_df[sales_df["YearMonth"] == selected_ym].copy()
non_zero_days = month_sales_all.loc[month_sales_all["Sales_INR"] > 0, "Day"]

if (sel_year, sel_month_num) == (now.year, now.month):
  default_cutoff = min(now.day, days_in_month)
elif not non_zero_days.empty:
  default_cutoff = int(non_zero_days.max())
else:
  default_cutoff = days_in_month

with f2:
  cutoff_day = st.slider(
      "Pro-Rata Cut-Off Day (Day 1 to Selected Day)",
      min_value=1,
      max_value=days_in_month,
      value=default_cutoff,
  )

with f3:
  unit_filter_list = ["All Units"] + tm_df[tm_df["YearMonth"] == selected_ym][
      "Unit Name"
  ].tolist()
  selected_unit = st.selectbox("Filter Unit", unit_filter_list, index=0)

with f4:
  st.write("")
  st.write("")
  if st.button("🔄 Sync Live Sheet", use_container_width=True, type="primary"):
    st.cache_data.clear()
    st.rerun()

# -----------------------------------------------------------------------------
# 5. Compute Unit-Wise & Group-Wise Pro-Rata Targets and Achievements
# -----------------------------------------------------------------------------
month_targets = tm_df[tm_df["YearMonth"] == selected_ym].copy()
if selected_unit != "All Units":
  month_targets = month_targets[month_targets["Unit Name"] == selected_unit]

summary_rows = []
for _, trow in month_targets.iterrows():
  u_name = trow["Unit Name"]
  m_target = float(trow["Sales Target"])
  u_target = float(trow["Unit Target"]) if pd.notna(trow["Unit Target"]) else np.nan

  u_sales_df = month_sales_all[month_sales_all["Unit Name"] == u_name]
  u_cutoff_df = u_sales_df[u_sales_df["Day"] <= cutoff_day]

  achieved_cutoff = float(u_cutoff_df["Sales_INR"].sum())
  achieved_full = float(u_sales_df["Sales_INR"].sum())

  expected_cutoff = (m_target / days_in_month) * cutoff_day
  pace_pct = (achieved_cutoff / expected_cutoff * 100) if expected_cutoff > 0 else 0.0
  full_pct = (achieved_full / m_target * 100) if m_target > 0 else 0.0
  variance_cutoff = achieved_cutoff - expected_cutoff

  units_cutoff = float(u_cutoff_df["Sales_Units"].sum()) if pd.notna(u_target) else np.nan
  units_full = float(u_sales_df["Sales_Units"].sum()) if pd.notna(u_target) else np.nan
  expected_units_cutoff = (
      (u_target / days_in_month) * cutoff_day if pd.notna(u_target) else np.nan
  )
  unit_pace_pct = (
      (units_cutoff / expected_units_cutoff * 100)
      if (pd.notna(expected_units_cutoff) and expected_units_cutoff > 0)
      else np.nan
  )

  summary_rows.append({
      "Unit Name": u_name,
      "Monthly Sales Target (₹)": m_target,
      f"Expected Target (Day 1–{cutoff_day}) (₹)": expected_cutoff,
      f"Achieved Sales (Day 1–{cutoff_day}) (₹)": achieved_cutoff,
      "Variance vs Expected (₹)": variance_cutoff,
      f"Completion % (Till Day {cutoff_day})": pace_pct,
      "Total Month Achieved (₹)": achieved_full,
      "Full Month Achievement %": full_pct,
      "Monthly Unit Target": u_target,
      f"Expected Units (Day 1–{cutoff_day})": expected_units_cutoff,
      f"Achieved Units (Day 1–{cutoff_day})": units_cutoff,
      "Unit Pace %": unit_pace_pct,
      "Total Month Units Achieved": units_full,
  })

summary_df = pd.DataFrame(summary_rows)

# Group Totals
grp_monthly_target = summary_df["Monthly Sales Target (₹)"].sum()
grp_expected_cutoff = summary_df[f"Expected Target (Day 1–{cutoff_day}) (₹)"].sum()
grp_achieved_cutoff = summary_df[f"Achieved Sales (Day 1–{cutoff_day}) (₹)"].sum()
grp_variance_cutoff = grp_achieved_cutoff - grp_expected_cutoff
grp_pace_pct = (
    (grp_achieved_cutoff / grp_expected_cutoff * 100)
    if grp_expected_cutoff > 0
    else 0.0
)
grp_achieved_full = summary_df["Total Month Achieved (₹)"].sum()
grp_full_pct = (
    (grp_achieved_full / grp_monthly_target * 100) if grp_monthly_target > 0 else 0.0
)

# -----------------------------------------------------------------------------
# 6. Top Group Summary KPIs
# -----------------------------------------------------------------------------
st.markdown(
    f'<div class="sub-header">Showing <b>{selected_month_label}</b> | '
    f"Pro-Rata Window: <b>Day 1 to Day {cutoff_day}</b> of <b>{days_in_month} days</b> "
    f"({cutoff_day / days_in_month * 100:.1f}% of month elapsed)</div>",
    unsafe_allow_html=True,
)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Group Monthly Target", f"₹{grp_monthly_target:,.0f}")
k2.metric(
    f"Expected Target (Day 1–{cutoff_day})",
    f"₹{grp_expected_cutoff:,.0f}",
    f"₹{grp_monthly_target / days_in_month:,.0f} / day",
    delta_color="off",
)
k3.metric(
    f"Achieved Sales (Day 1–{cutoff_day})",
    f"₹{grp_achieved_cutoff:,.0f}",
    f"₹{grp_variance_cutoff:+,.0f} vs Expected",
)
k4.metric(
    f"Pro-Rata Completion (Till Day {cutoff_day})",
    f"{grp_pace_pct:.1f}%",
    f"{grp_pace_pct - 100:+.1f}% vs Pace",
)
k5.metric(
    "Total Month Achieved (All Recorded Days)",
    f"₹{grp_achieved_full:,.0f}",
    f"{grp_full_pct:.1f}% of Monthly Target",
)

st.divider()

# -----------------------------------------------------------------------------
# 7. Dashboard Tabs
# -----------------------------------------------------------------------------
tab_summary, tab_units, tab_daily, tab_export = st.tabs([
    "📊 Group & Unit Summary",
    "🏭 Unit Target & Volume Tracking",
    "📈 Daily Cumulative Pace",
    "📋 Daily Sales Ledger & Export",
])

# --- TAB 1: Group & Unit Summary ---
with tab_summary:
  st.subheader(
      f"Unit-Wise Target vs. Achievement — {selected_month_label} (Day 1 to Day {cutoff_day})"
  )

  # Grouped Bar Chart: Expected vs Achieved up to Cutoff Day
  fig_comp = go.Figure()
  fig_comp.add_trace(
      go.Bar(
          x=summary_df["Unit Name"],
          y=summary_df[f"Expected Target (Day 1–{cutoff_day}) (₹)"],
          name=f"Expected Target (Day 1–{cutoff_day})",
          marker_color="#94A3B8",
      )
  )
  fig_comp.add_trace(
      go.Bar(
          x=summary_df["Unit Name"],
          y=summary_df[f"Achieved Sales (Day 1–{cutoff_day}) (₹)"],
          name=f"Achieved Sales (Day 1–{cutoff_day})",
          marker_color="#1B365D",
      )
  )
  fig_comp.update_layout(
      barmode="group",
      height=380,
      yaxis_title="Amount (₹)",
      margin=dict(l=10, r=10, t=20, b=10),
      hovermode="x unified",
  )
  st.plotly_chart(fig_comp, use_container_width=True)

  # Unit Performance Table
  display_sales_cols = [
      "Unit Name",
      "Monthly Sales Target (₹)",
      f"Expected Target (Day 1–{cutoff_day}) (₹)",
      f"Achieved Sales (Day 1–{cutoff_day}) (₹)",
      "Variance vs Expected (₹)",
      f"Completion % (Till Day {cutoff_day})",
      "Total Month Achieved (₹)",
      "Full Month Achievement %",
  ]
  st.dataframe(
      summary_df[display_sales_cols].style.format({
          "Monthly Sales Target (₹)": "₹{:,.0f}",
          f"Expected Target (Day 1–{cutoff_day}) (₹)": "₹{:,.0f}",
          f"Achieved Sales (Day 1–{cutoff_day}) (₹)": "₹{:,.0f}",
          "Variance vs Expected (₹)": "₹{:+,.0f}",
          f"Completion % (Till Day {cutoff_day})": "{:.1f}%",
          "Total Month Achieved (₹)": "₹{:,.0f}",
          "Full Month Achievement %": "{:.1f}%",
      }),
      use_container_width=True,
      hide_index=True,
  )

# --- TAB 2: Unit Volume Target Tracking ---
with tab_units:
  st.subheader("Units with Volume (Unit) Targets")
  unit_vol_df = summary_df[summary_df["Monthly Unit Target"].notna()].copy()

  if not unit_vol_df.empty:
    vol_cols = [
        "Unit Name",
        "Monthly Unit Target",
        f"Expected Units (Day 1–{cutoff_day})",
        f"Achieved Units (Day 1–{cutoff_day})",
        "Unit Pace %",
        "Total Month Units Achieved",
    ]
    st.dataframe(
        unit_vol_df[vol_cols].style.format({
            "Monthly Unit Target": "{:,.0f}",
            f"Expected Units (Day 1–{cutoff_day})": "{:,.0f}",
            f"Achieved Units (Day 1–{cutoff_day})": "{:,.0f}",
            "Unit Pace %": "{:.1f}%",
            "Total Month Units Achieved": "{:,.0f}",
        }),
        use_container_width=True,
        hide_index=True,
    )
  else:
    st.info("No volume unit targets are configured for the selected filter.")

# --- TAB 3: Daily Cumulative Pace ---
with tab_daily:
  st.subheader(
      f"Daily Cumulative Sales vs. Pro-Rata Target Line ({selected_unit})"
  )
  filtered_daily = month_sales_all[
      month_sales_all["Unit Name"].isin(summary_df["Unit Name"])
  ]
  daily_agg = (
      filtered_daily.groupby("Day", as_index=False)["Sales_INR"]
      .sum()
      .sort_values("Day")
  )
  all_days_df = pd.DataFrame({"Day": range(1, days_in_month + 1)})
  pace_chart_df = all_days_df.merge(daily_agg, on="Day", how="left").fillna(
      {"Sales_INR": 0.0}
  )
  pace_chart_df["Cumulative Achieved"] = pace_chart_df["Sales_INR"].cumsum()
  pace_chart_df["Expected Cumulative Target"] = (
      grp_monthly_target / days_in_month
  ) * pace_chart_df["Day"]

  fig_line = go.Figure()
  fig_line.add_trace(
      go.Scatter(
          x=pace_chart_df["Day"],
          y=pace_chart_df["Cumulative Achieved"],
          mode="lines+markers",
          name="Cumulative Achieved Sales",
          line=dict(color="#1B365D", width=3),
      )
  )
  fig_line.add_trace(
      go.Scatter(
          x=pace_chart_df["Day"],
          y=pace_chart_df["Expected Cumulative Target"],
          mode="lines",
          name="Linear Target Pace",
          line=dict(color="#E67E22", width=2, dash="dash"),
      )
  )
  fig_line.add_vline(
      x=cutoff_day,
      line_dash="dot",
      line_color="#16A34A",
      annotation_text=f"Cut-Off Day {cutoff_day}",
  )
  fig_line.update_layout(
      height=390,
      xaxis_title="Day of Month",
      yaxis_title="Cumulative Sales (₹)",
      hovermode="x unified",
  )
  st.plotly_chart(fig_line, use_container_width=True)

# --- TAB 4: Daily Sales Ledger & Excel Export ---
with tab_export:
  st.subheader(f"Daily Sales Entries — {selected_month_label}")
  ledger_view = month_sales_all[
      month_sales_all["Unit Name"].isin(summary_df["Unit Name"])
  ].copy()
  ledger_view = ledger_view.sort_values(["Date", "Unit Name"], ascending=[False, True])

  buf = BytesIO()
  with pd.ExcelWriter(buf, engine="openpyxl") as writer:
    summary_df.to_excel(writer, index=False, sheet_name="Unit_Target_Summary")
    ledger_view.drop(columns=["YearMonth", "Day"], errors="ignore").to_excel(
        writer, index=False, sheet_name="Daily_Sales_Ledger"
    )

  st.download_button(
      label="📥 Download Summary & Daily Ledger (.xlsx)",
      data=buf.getvalue(),
      file_name=f"Ruchi_Group_Performance_{selected_ym}_Day{cutoff_day}.xlsx",
      mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      type="primary",
  )

  st.dataframe(
      ledger_view[["Date", "Unit Name", "Sales_INR", "Sales_Units"]].style.format(
          {"Sales_INR": "₹{:,.2f}", "Sales_Units": "{:,.2f}"}
      ),
      use_container_width=True,
      hide_index=True,
  )
