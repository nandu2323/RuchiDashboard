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
# 1. Page Configuration & Modern Executive CSS Theme
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Ruchi Group | Executive Sales & Target Command",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Subtle light-slate canvas */
        .stApp {
            background-color: #F4F7FB;
        }

        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1420px;
        }

        /* Hero Banner */
        .hero-banner {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 55%, #1E3A8A 100%);
            border-radius: 18px;
            padding: 26px 32px;
            color: #FFFFFF;
            box-shadow: 0 12px 30px -8px rgba(15, 23, 42, 0.28);
            margin-bottom: 1.25rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
        }
        .hero-title {
            font-size: 1.75rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0;
            color: #FFFFFF;
        }
        .hero-sub {
            font-size: 0.92rem;
            color: #CBD5E1;
            margin-top: 4px;
        }
        .hero-badge {
            background: rgba(255, 255, 255, 0.12);
            border: 1px solid rgba(255, 255, 255, 0.22);
            backdrop-filter: blur(8px);
            padding: 8px 16px;
            border-radius: 999px;
            font-size: 0.85rem;
            font-weight: 600;
            color: #F8FAFC;
        }

        /* Custom Executive KPI Cards */
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 18px 20px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
            height: 100%;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
        }
        .kpi-label {
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #64748B;
            margin-bottom: 6px;
        }
        .kpi-value {
            font-size: 1.55rem;
            font-weight: 800;
            color: #0F172A;
            letter-spacing: -0.02em;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.82rem;
            font-weight: 600;
            margin-top: 8px;
            display: inline-block;
            padding: 3px 9px;
            border-radius: 999px;
        }
        .pill-green { background: #DCFCE7; color: #15803D; }
        .pill-amber { background: #FEF3C7; color: #B45309; }
        .pill-red   { background: #FEE2E2; color: #B91C1C; }
        .pill-slate { background: #F1F5F9; color: #475569; }

        /* Progress Bar */
        .prog-track {
            width: 100%;
            height: 8px;
            background: #E2E8F0;
            border-radius: 999px;
            overflow: hidden;
            margin-top: 10px;
        }
        .prog-fill {
            height: 100%;
            border-radius: 999px;
            transition: width 0.4s ease;
        }

        /* Unit Scorecard */
        .unit-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 15px;
            padding: 16px 18px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
            margin-bottom: 14px;
            transition: all 0.18s ease;
        }
        .unit-card:hover {
            border-color: #93C5FD;
            box-shadow: 0 8px 20px rgba(30, 58, 138, 0.08);
        }
        .unit-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }
        .unit-title {
            font-size: 1.02rem;
            font-weight: 700;
            color: #0F172A;
        }
        .unit-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
            margin-top: 10px;
            font-size: 0.82rem;
        }
        .unit-stat-lbl { color: #64748B; font-size: 0.75rem; }
        .unit-stat-val { color: #1E293B; font-weight: 700; font-size: 0.9rem; }

        /* Login Box */
        .login-card {
            max-width: 440px;
            margin: 60px auto 20px auto;
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 20px;
            padding: 32px;
            box-shadow: 0 20px 40px -15px rgba(15, 23, 42, 0.12);
            text-align: center;
        }

        /* Clean Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background-color: #E2E8F0;
            padding: 5px;
            border-radius: 12px;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 9px;
            padding: 8px 18px;
            font-weight: 600;
            color: #475569;
        }
        .stTabs [aria-selected="true"] {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# -----------------------------------------------------------------------------
# Indian Numbering System Formatter (Hundreds, Thousands, Lakhs, Crores)
# -----------------------------------------------------------------------------
def format_indian(
    val, decimals: int = 0, prefix: str = "", show_plus: bool = False
) -> str:
  if val is None or (isinstance(val, float) and np.isnan(val)):
    return "—"
  sign = "-" if val < 0 else ("+" if (show_plus and val > 0) else "")
  abs_val = abs(float(val))
  fixed = f"{abs_val:.{decimals}f}"
  if "." in fixed:
    int_part, dec_part = fixed.split(".")
    dec_str = "." + dec_part
  else:
    int_part = fixed
    dec_str = ""

  if len(int_part) > 3:
    last3 = int_part[-3:]
    rest = int_part[:-3]
    groups = []
    while len(rest) > 2:
      groups.append(rest[-2:])
      rest = rest[:-2]
    if rest:
      groups.append(rest)
    int_formatted = ",".join(reversed(groups)) + "," + last3
  else:
    int_formatted = int_part

  return f"{sign}{prefix}{int_formatted}{dec_str}"


def fmt_inr(val) -> str:
  return format_indian(val, decimals=0, prefix="₹", show_plus=False)


def fmt_inr_signed(val) -> str:
  return format_indian(val, decimals=0, prefix="₹", show_plus=True)


def fmt_inr_dec(val) -> str:
  return format_indian(val, decimals=2, prefix="₹", show_plus=False)


def fmt_units(val) -> str:
  return format_indian(val, decimals=0, prefix="", show_plus=False)


def fmt_units_dec(val) -> str:
  return format_indian(val, decimals=2, prefix="", show_plus=False)


def status_colors(pct: float):
  if pct >= 100.0:
    return "#16A34A", "pill-green", "On Track"
  elif pct >= 80.0:
    return "#D97706", "pill-amber", "Near Pace"
  else:
    return "#DC2626", "pill-red", "Behind Pace"


# -----------------------------------------------------------------------------
# 2. Password Protection (Uses st.secrets["app_password"])
# -----------------------------------------------------------------------------
if "authenticated" not in st.session_state:
  st.session_state.authenticated = False

if not st.session_state.authenticated:
  st.markdown(
      """
      <div class="login-card">
          <div style="font-size:2.2rem; margin-bottom:8px;">💎</div>
          <div style="font-size:1.45rem; font-weight:800; color:#0F172A;">Ruchi Group</div>
          <div style="font-size:0.9rem; color:#64748B; margin-bottom:18px;">Executive Sales & Target Command Center</div>
      </div>
      """,
      unsafe_allow_html=True,
  )
  _, c_mid, _ = st.columns([1.2, 1, 1.2])
  with c_mid:
    pwd = st.text_input(
        "Access Passcode", type="password", placeholder="Enter passcode..."
    )
    if st.button("Unlock Dashboard →", type="primary", use_container_width=True):
      if pwd == st.secrets.get("app_password", ""):
        st.session_state.authenticated = True
        st.rerun()
      else:
        st.error("Incorrect passcode. Please try again.")
  st.stop()

# -----------------------------------------------------------------------------
# 3. Live Google Sheets Multi-Tab Loader
# -----------------------------------------------------------------------------
conn = st.connection("gsheets", type=GSheetsConnection)


def parse_sheet_date_column(
    series: pd.Series, fallback_year: int | None = None
) -> pd.Series:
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

  num_vals = pd.to_numeric(s, errors="coerce")
  if num_vals.notna().sum() > len(s.dropna()) * 0.5:
    return pd.to_datetime(
        num_vals, unit="D", origin="1899-12-30", errors="coerce"
    )

  has_short_month = s.dropna().str.match(r"^[A-Za-z]{3,9}-\d{1,2}$").mean() > 0.5
  if has_short_month:
    s_with_year = s.apply(
        lambda x: f"{x}-{fallback_year}" if pd.notna(x) else x
    )
    return pd.to_datetime(
        s_with_year, format="%b-%d-%Y", errors="coerce"
    ).fillna(pd.to_datetime(s_with_year, errors="coerce"))

  iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
  if iso.notna().sum() >= len(s.dropna()) * 0.8:
    return iso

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


with st.spinner("Syncing live Google Sheets..."):
  tm_df, sales_df, diag_df = load_all_sheets()

if tm_df.empty:
  st.error("No valid target rows found in 'Target Master'.")
  st.stop()

# -----------------------------------------------------------------------------
# 4. Interactive Control Strip
# -----------------------------------------------------------------------------
month_options_df = (
    tm_df[["YearMonth", "MonthName"]]
    .drop_duplicates()
    .sort_values("YearMonth", ascending=False)
)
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

# Hero Header
st.markdown(
    f"""
    <div class="hero-banner">
        <div>
            <div class="hero-title">Ruchi Group — Sales & Target Command</div>
            <div class="hero-sub">Real-time multi-entity target pacing, daily run-rate intelligence & volume tracking</div>
        </div>
        <div class="hero-badge">🟢 Live Google Sheets Sync • {len(tm_df['Unit Name'].unique())} Active Units</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Filter Controls inside a sleek container
with st.container(border=True):
  c_m, c_u, c_d, c_btn = st.columns([1.6, 1.8, 2.6, 1.1])

  with c_m:
    selected_month_label = st.selectbox("📅 Target Month", month_labels, index=0)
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

  with c_u:
    unit_filter_list = ["All Group Entities"] + tm_df[
        tm_df["YearMonth"] == selected_ym
    ]["Unit Name"].tolist()
    selected_unit = st.selectbox("🏢 Business Entity", unit_filter_list, index=0)

  with c_d:
    cutoff_day = st.slider(
        f"⏱️ Pro-Rata Cut-Off Day (Day 1 to Day {days_in_month})",
        min_value=1,
        max_value=days_in_month,
        value=default_cutoff,
    )

  with c_btn:
    st.write("")
    if st.button("🔄 Refresh", use_container_width=True, type="primary"):
      st.cache_data.clear()
      st.rerun()

# -----------------------------------------------------------------------------
# 5. Compute Unit-Wise & Group-Wise Metrics
# -----------------------------------------------------------------------------
month_targets = tm_df[tm_df["YearMonth"] == selected_ym].copy()
if selected_unit != "All Group Entities":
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
  daily_avg = achieved_cutoff / cutoff_day if cutoff_day > 0 else 0.0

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
      "Expected Target": expected_cutoff,
      "Achieved Sales": achieved_cutoff,
      "Variance": variance_cutoff,
      "Pace %": pace_pct,
      "Daily Avg": daily_avg,
      "Total Month Achieved (₹)": achieved_full,
      "Full Month %": full_pct,
      "Monthly Unit Target": u_target,
      "Expected Units": expected_units_cutoff,
      "Achieved Units": units_cutoff,
      "Unit Pace %": unit_pace_pct,
      "Total Month Units": units_full,
  })

summary_df = pd.DataFrame(summary_rows)

grp_monthly_target = summary_df["Monthly Sales Target (₹)"].sum()
grp_expected_cutoff = summary_df["Expected Target"].sum()
grp_achieved_cutoff = summary_df["Achieved Sales"].sum()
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
grp_daily_rr = grp_achieved_cutoff / cutoff_day if cutoff_day > 0 else 0.0
rem_days = max(0, days_in_
