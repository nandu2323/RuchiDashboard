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


def parse_sheet_date_column(
    series: pd.Series, fallback_year: int | None = None
) -> pd.Series:
  """Parses Google Sheet dates cleanly, fixing 'mmm-d' strings (e.g. 'Nov-26')

  that Python 3.14 defaults to Year 0001, as well as 'mm-dd-yy' and ISO dates.
  """
  if fallback_year is None:
    fallback_year = datetime.now().year

  if pd.api.types.is_datetime64_any_dtype(series):
    dt = pd.to_datetime(series, errors="coerce")
    return dt.apply(
        lambda d: d.replace(year=fallback_year)
        if (pd.notna(d) and d.year < 2000)
        else d
    )

  s = series.astype(str).str.strip()
  s = s.replace({"": np.nan, "None": np.nan, "nan": np.nan, "NaT": np.nan})

  # Numeric Excel/Google serial dates
  num_vals = pd.to_numeric(s, errors="coerce")
  if num_vals.notna().sum() > len(s.dropna()) * 0.5:
    return pd.to_datetime(
        num_vals, unit="D", origin="1899-12-30", errors="coerce"
    )

  # Handle 'mmm-d' or 'mmm-dd' without a 4-digit year (like 'Nov-26' from Target Master)
  # If a value looks like 'Nov-26' (3-letter month + 1-2 digits), attach fallback_year
  has_short_month = s.dropna().str.match(r"^[A-Za-z]{3,9}-\d{1,2}$").mean() > 0.5
  if has_short_month:
    s_with_year = s.apply(
        lambda x: f"{x}-{fallback_year}" if pd.notna(x) else x
    )
    parsed_short = pd.to_datetime(
        s_with_year, format="%b-%d-%Y", errors="coerce"
    ).fillna(pd.to_datetime(s_with_year, errors="coerce"))
    return parsed_short

  # Try ISO (YYYY-MM-DD)
  iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
  if iso.notna().sum() >= len(s.dropna()) * 0.8:
    return iso

  # Compare US (mm-dd-yy / mm/dd/yyyy) vs UK/India (dd-mm-yy / dd/mm/yyyy)
  d_us = pd.to_datetime(s, dayfirst=False, errors="coerce")
  d_uk = pd.to_datetime(s, dayfirst=True, errors="coerce")

  us_valid = d_us.notna().sum()
  uk_valid = d_uk.notna().sum()

  if us_valid > uk_valid:
    chosen = d_us
  elif uk_valid > us_valid:
    chosen = d_uk
  else:
    us_months = d_us.dropna().dt.to_period("M").nunique()
    uk_months = d_uk.dropna().dt.to_period("M").nunique()
    chosen = d_us if us_months <= uk_months else d_uk

  # Guard against Year 0001 on any remaining partial date strings
  return chosen.apply(
      lambda d: d.replace(year=fallback_year)
      if (pd.notna(d) and d.year < 2000)
      else d
  )


def clean_numeric(series: pd.Series) -> pd.Series:
  cleaned = (
      series.astype(str)
      .str.replace(",", "", regex=False)
      .str.replace("₹", "", regex=False)
      .str.replace("Rs.", "", regex=False)
      .str.replace("Rs", "", regex=False)
      .str.strip()
  )
  return pd.to_numeric(cleaned, errors="coerce")


@st.cache_data(ttl=120, show_spinner=False)
def load_all_sheets():
  tm_raw = conn.read(worksheet="Target Master", ttl=60)
  tm = tm_raw.dropna(how="all").copy()
  tm.columns = [str(c).strip() for c in tm.columns]
  tm["Unit Name"] = tm["Unit Name"].astype(str).str.strip()

  # Read all unit tabs first so we know the exact active year(s) in the workbook
  tab_aliases = {
      "Chemicoat Chennai": ["Chemicoat Chennai ", "Chemicoat Chennai"],
      "Ruchi Packaging": ["Ruchi Packaging", "Ruchi Packaging "],
      "Rana Packers": ["Rana Packers", "Rana Packers "],
      "Chemicoat Sivakasi": ["Chemicoat Sivakasi", "Chemicoat Sivakasi "],
      "Chemicoat Offset": ["Chemicoat Offset", "Chemicoat Offset "],
      "Ammaa Traders": ["Ammaa Traders", "Ammaa Traders "],
      "SG Wholesale": ["SG Wholesale", "SG Wholesale "],
      "Vijaya Retail": ["Vijaya Retail", "Vijaya Retail "],
      "SG Retail": ["SG Retail", "SG Retail "],
  }

  unit_frames = []
  diagnostics = []

  for unit in tm["Unit Name"].unique():
    candidates = tab_aliases.get(unit, [unit, f"{unit} "])
    df_u = None
    matched_tab = None

    for tab_name in candidates:
      try:
        temp = conn.read(worksheet=tab_name, ttl=60)
        if temp is not None and not temp.dropna(how="all").empty:
          df_u = temp
          matched_tab = tab_name
          break
      except Exception:
        continue

    if df_u is None or df_u.dropna(how="all").empty:
      diagnostics.append({
          "Unit": unit,
          "Tab Found": "❌ Not Found",
          "Sales Col": "-",
          "Rows": 0,
          "Detected Months": "-",
          "Total Sales": 0.0,
      })
      continue

    df_u = df_u.dropna(how="all").copy()
    df_u.columns = [str(c).strip() for c in df_u.columns]

    date_col = next((c for c in df_u.columns if "date" in c.lower()), None)
    if date_col is None:
      diagnostics.append({
          "Unit": unit,
          "Tab Found": f"⚠️ '{matched_tab}' (No Date col)",
          "Sales Col": str(list(df_u.columns)),
          "Rows": len(df_u),
          "Detected Months": "-",
          "Total Sales": 0.0,
      })
      continue

    df_u["ParsedDate"] = parse_sheet_date_column(df_u[date_col])
    df_u = df_u.dropna(subset=["ParsedDate"]).copy()

    sales_col = None
    for exact_try in ["Sales Value", "Sale Value", "Sales", "Sale"]:
      match = next(
          (c for c in df_u.columns if c.lower() == exact_try.lower()), None
      )
      if match:
        sales_col = match
        break
    if sales_col is None:
      sales_col = next(
          (
              c
              for c in df_u.columns
              if "sale" in c.lower() and "unit" not in c.lower()
          ),
          None,
      )

    if sales_col is None:
      diagnostics.append({
          "Unit": unit,
          "Tab Found": f"⚠️ '{matched_tab}' (No Sales col)",
          "Sales Col": str(list(df_u.columns)),
          "Rows": len(df_u),
          "Detected Months": "-",
          "Total Sales": 0.0,
      })
      continue

    unit_col = next(
        (
            c
            for c in df_u.columns
            if "unit" in c.lower() or "qty" in c.lower()
        ),
        None,
    )

    df_u["Sales_INR"] = clean_numeric(df_u[sales_col]).fillna(0.0)
    df_u["Sales_Units"] = (
        clean_numeric(df_u[unit_col]).fillna(0.0) if unit_col else 0.0
    )
    df_u["Unit Name"] = unit
    df_u["Date"] = df_u["ParsedDate"]
    df_u["YearMonth"] = df_u["Date"].dt.strftime("%Y-%m")
    df_u["Day"] = df_u["Date"].dt.day

    detected_yms = ", ".join(sorted(df_u["YearMonth"].unique()))
    diagnostics.append({
        "Unit": unit,
        "Tab Found": f"✅ '{matched_tab}'",
        "Sales Col": sales_col,
        "Rows": len(df_u),
        "Detected Months": detected_yms,
        "Total Sales": float(df_u["Sales_INR"].sum()),
    })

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

  # Infer the dominant year from unit sales tabs so 'Nov-26' in Target Master aligns with '2026-11'
  if not sales_df.empty:
    inferred_year = int(sales_df["Date"].dt.year.mode().iloc[0])
  else:
    inferred_year = datetime.now().year

  tm["Date"] = parse_sheet_date_column(tm["Date"], fallback_year=inferred_year)
  tm = tm.dropna(subset=["Date"])
  tm["YearMonth"] = tm["Date"].dt.strftime("%Y-%m")
  tm["MonthName"] = tm["Date"].dt.strftime("%B")
  tm["Sales Target"] = clean_numeric(tm["Sales Target"]).fillna(0.0)
  tm["Unit Target"] = (
      clean_numeric(tm["Unit Target"]) if "Unit Target" in tm.columns else np.nan
  )

  return tm, sales_df, pd.DataFrame(diagnostics)


with st.spinner("Syncing Target Master & all Unit tabs from Google Sheets..."):
  tm_df, sales_df, diag_df = load_all_sheets()

if tm_df.empty:
  st.error("No valid target rows found in the 'Target Master' tab.")
  st.stop()

# -----------------------------------------------------------------------------
# 4. Top Filter Bar (Month Name Dropdown, Cut-Off Day Selector, Refresh)
# -----------------------------------------------------------------------------
month_options_df = (
    tm_df[["YearMonth", "MonthName"]]
    .drop_duplicates()
    .sort_values("YearMonth", ascending=False)
)

# Display just the Month Name (e.g., "November"); append year only if same month exists across multiple years
dup_names = month_options_df["MonthName"].duplicated(keep=False)
month_options_df["DisplayLabel"] = np.where(
    dup_names,
    month_options_df["MonthName"] + " (" + month_options_df["YearMonth"].str[:4] + ")",
    month_options_df["MonthName"],
)

month_map = dict(
    zip(month_options_df["DisplayLabel"], month_options_df["YearMonth"])
)
month_labels = list(month_map.keys())

f1, f2, f3, f4 = st.columns([2, 2.2, 2, 1.3])

with f1:
  selected_month_label = st.selectbox("Select Month", month_labels, index=0)
  selected_ym = month_map[selected_month_label]

sel_year, sel_month_num = map(int, selected_ym.split("-"))
days_in_month = calendar.monthrange(sel_year, sel_month_num)[1]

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
    f'<div class="sub-header">Month: <b>{selected_month_label}</b> | '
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

with tab_summary:
  st.subheader(
      f"Unit-Wise Target vs. Achievement — {selected_month_label} (Day 1 to Day {cutoff_day})"
  )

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

with tab_export:
  st.subheader(f"Daily Sales Entries — {selected_month_label}")
  ledger_view = month_sales_all[
      month_sales_all["Unit Name"].isin(summary_df["Unit Name"])
  ].copy()
  ledger_view = ledger_view.sort_values(
      ["Date", "Unit Name"], ascending=[False, True]
  )

  buf = BytesIO()
  with pd.ExcelWriter(buf, engine="openpyxl") as writer:
    summary_df.to_excel(writer, index=False, sheet_name="Unit_Target_Summary")
    ledger_view.drop(columns=["YearMonth", "Day"], errors="ignore").to_excel(
        writer, index=False, sheet_name="Daily_Sales_Ledger"
    )

  st.download_button(
      label="📥 Download Summary & Daily Ledger (.xlsx)",
      data=buf.getvalue(),
      file_name=f"Ruchi_Group_Performance_{selected_month_label}_Day{cutoff_day}.xlsx",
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

with st.expander("🔍 Live Google Sheet Tab Connection & Date Diagnostics"):
  st.dataframe(
      diag_df.style.format({"Total Sales": "₹{:,.2f}"}),
      use_container_width=True,
      hide_index=True,
  )
