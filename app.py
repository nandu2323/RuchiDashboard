import calendar
from datetime import datetime
from io import BytesIO
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="Ruchi Group | Executive Sales Command", page_icon="💎", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
.stApp { background-color: #F4F7FB; }
.block-container { padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1420px; }
.hero { background: linear-gradient(135deg, #0F172A 0%, #1E293B 55%, #1E3A8A 100%); border-radius: 18px; padding: 24px 30px; color: #FFF; box-shadow: 0 12px 28px -8px rgba(15,23,42,0.28); margin-bottom: 1.2rem; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px; }
.hero-title { font-size: 1.7rem; font-weight: 800; letter-spacing: -0.02em; margin: 0; }
.hero-sub { font-size: 0.9rem; color: #CBD5E1; margin-top: 4px; }
.hero-badge { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.22); padding: 7px 15px; border-radius: 999px; font-size: 0.84rem; font-weight: 600; }
.kpi-card { background: #FFF; border: 1px solid #E2E8F0; border-radius: 16px; padding: 16px 18px; box-shadow: 0 4px 14px rgba(15,23,42,0.04); height: 100%; }
.cat-card { background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%); border: 1px solid #DBEAFE; border-left: 4px solid #1E3A8A; border-radius: 14px; padding: 14px 18px; box-shadow: 0 3px 10px rgba(15,23,42,0.03); }
.kpi-lbl { font-size: 0.74rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: #64748B; margin-bottom: 4px; }
.kpi-val { font-size: 1.44rem; font-weight: 800; color: #0F172A; letter-spacing: -0.02em; }
.pill { font-size: 0.78rem; font-weight: 600; margin-top: 7px; display: inline-block; padding: 3px 9px; border-radius: 999px; }
.p-green { background: #DCFCE7; color: #15803D; }
.p-amber { background: #FEF3C7; color: #B45309; }
.p-red   { background: #FEE2E2; color: #B91C1C; }
.p-slate { background: #F1F5F9; color: #475569; }
.p-blue  { background: #DBEAFE; color: #1E40AF; }
.track { width: 100%; height: 7px; background: #E2E8F0; border-radius: 999px; overflow: hidden; margin-top: 9px; }
.fill { height: 100%; border-radius: 999px; }
.u-card { background: #FFF; border: 1px solid #E2E8F0; border-radius: 15px; padding: 15px 17px; box-shadow: 0 2px 10px rgba(15,23,42,0.03); margin-bottom: 14px; }
.u-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.u-title { font-size: 1rem; font-weight: 700; color: #0F172A; }
.u-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; }
.u-lbl { color: #64748B; font-size: 0.74rem; }
.u-val { color: #1E293B; font-weight: 700; font-size: 0.88rem; }
.login-box { max-width: 420px; margin: 60px auto 16px auto; background: #FFF; border: 1px solid #E2E8F0; border-radius: 20px; padding: 30px; box-shadow: 0 20px 40px -15px rgba(15,23,42,0.12); text-align: center; }
.stTabs [data-baseweb="tab-list"] { gap: 8px; background: #E2E8F0; padding: 5px; border-radius: 12px; }
.stTabs [data-baseweb="tab"] { border-radius: 9px; padding: 8px 16px; font-weight: 600; color: #475569; }
.stTabs [aria-selected="true"] { background: #FFF !important; color: #0F172A !important; box-shadow: 0 2px 6px rgba(15,23,42,0.08); }
</style>
""", unsafe_allow_html=True)

# --- Business Category Mapping ---
CATEGORY_MAP = {
    "Ruchi Packaging": "Manufacturing",
    "Rana Packers": "Manufacturing",
    "Ammaa Traders": "Trading",
    "SG Wholesale": "Trading",
    "Chemicoat Chennai": "Trading",
    "Chemicoat Sivakasi": "Trading",
    "Chemicoat Offset": "Trading",
    "SG Retail": "Retail",
    "Vijaya Retail": "Retail",
}
CATEGORIES = ["Manufacturing", "Trading", "Retail"]

def get_category(unit_name):
    return CATEGORY_MAP.get(str(unit_name).strip(), "Other")

# --- Indian Number Formatter ---
def fmt_ind(val, dec=0, prefix="", plus=False):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "—"
    sign = "-" if val < 0 else ("+" if (plus and val > 0) else "")
    fixed = f"{abs(float(val)):.{dec}f}"
    ip, dp = (fixed.split(".")[0], "." + fixed.split(".")[1]) if "." in fixed else (fixed, "")
    if len(ip) > 3:
        last3, rest, grps = ip[-3:], ip[:-3], []
        while len(rest) > 2:
            grps.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            grps.append(rest)
        ip = ",".join(reversed(grps)) + "," + last3
    return f"{sign}{prefix}{ip}{dp}"

fmt_inr = lambda v: fmt_ind(v, 0, "₹", False)
fmt_inr_s = lambda v: fmt_ind(v, 0, "₹", True)
fmt_inr_d = lambda v: fmt_ind(v, 2, "₹", False)
fmt_u = lambda v: fmt_ind(v, 0, "", False)
fmt_u_d = lambda v: fmt_ind(v, 2, "", False)

def status_meta(pct):
    if pct >= 100: return "#16A34A", "p-green", "On Track"
    if pct >= 80:  return "#D97706", "p-amber", "Near Pace"
    return "#DC2626", "p-red", "Behind Pace"

# --- Password Gate ---
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown('<div class="login-box"><div style="font-size:2rem;">💎</div><div style="font-size:1.4rem;font-weight:800;color:#0F172A;">Ruchi Group</div><div style="font-size:0.88rem;color:#64748B;">Executive Sales & Target Command</div></div>', unsafe_allow_html=True)
    _, mid, _ = st.columns([1.2, 1, 1.2])
    with mid:
        pwd = st.text_input("Access Passcode", type="password", placeholder="Enter passcode...")
        if st.button("Unlock Dashboard →", type="primary", use_container_width=True):
            if pwd == st.secrets.get("app_password", ""):
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Incorrect passcode.")
    st.stop()

# --- Google Sheets Multi-Tab Loader ---
conn = st.connection("gsheets", type=GSheetsConnection)

def parse_dates(series, fallback_year=None):
    yr = fallback_year or datetime.now().year
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series, errors="coerce").apply(lambda d: d.replace(year=yr) if (pd.notna(d) and d.year < 2000) else d)
    s = series.astype(str).str.strip().replace({"": np.nan, "None": np.nan, "nan": np.nan, "NaT": np.nan})
    nums = pd.to_numeric(s, errors="coerce")
    if nums.notna().sum() > len(s.dropna()) * 0.5:
        return pd.to_datetime(nums, unit="D", origin="1899-12-30", errors="coerce")
    if s.dropna().str.match(r"^[A-Za-z]{3,9}-\d{1,2}$").mean() > 0.5:
        sy = s.apply(lambda x: f"{x}-{yr}" if pd.notna(x) else x)
        return pd.to_datetime(sy, format="%b-%d-%Y", errors="coerce").fillna(pd.to_datetime(sy, errors="coerce"))
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    if iso.notna().sum() >= len(s.dropna()) * 0.8:
        return iso
    d_us, d_uk = pd.to_datetime(s, dayfirst=False, errors="coerce"), pd.to_datetime(s, dayfirst=True, errors="coerce")
    chosen = d_us if (d_us.notna().sum() > d_uk.notna().sum() or (d_us.notna().sum() == d_uk.notna().sum() and d_us.dropna().dt.to_period("M").nunique() <= d_uk.dropna().dt.to_period("M").nunique())) else d_uk
    return chosen.apply(lambda d: d.replace(year=yr) if (pd.notna(d) and d.year < 2000) else d)

def clean_num(series):
    return pd.to_numeric(series.astype(str).str.replace(",", "", regex=False).str.replace("₹", "", regex=False).str.replace("Rs.", "", regex=False).str.strip(), errors="coerce")

@st.cache_data(ttl=120, show_spinner=False)
def load_sheets():
    tm = conn.read(worksheet="Target Master", ttl=60).dropna(how="all").copy()
    tm.columns = [str(c).strip() for c in tm.columns]
    tm["Unit Name"] = tm["Unit Name"].astype(str).str.strip()
    tm["Category"] = tm["Unit Name"].map(get_category)
    aliases = {"Chemicoat Chennai": ["Chemicoat Chennai ", "Chemicoat Chennai"]}
    frames, diags = [], []

    for unit in tm["Unit Name"].unique():
        cat = get_category(unit)
        df_u, matched = None, None
        for t in aliases.get(unit, [unit, f"{unit} "]):
            try:
                tmp = conn.read(worksheet=t, ttl=60)
                if tmp is not None and not tmp.dropna(how="all").empty:
                    df_u, matched = tmp, t
                    break
            except Exception:
                continue
        if df_u is None:
            diags.append({"Entity": unit, "Category": cat, "Sheet Status": "❌ Tab Not Found", "Last Date Available": "—", "Last Non-Zero Sales Date": "—", "Rows": 0, "Total Sheet Sales": 0.0})
            continue
        df_u = df_u.dropna(how="all").copy()
        df_u.columns = [str(c).strip() for c in df_u.columns]
        d_col = next((c for c in df_u.columns if "date" in c.lower()), None)
        s_col = next((c for c in df_u.columns if c.lower() in ["sales value", "sale value", "sales", "sale"]), None) or next((c for c in df_u.columns if "sale" in c.lower() and "unit" not in c.lower()), None)
        u_col = next((c for c in df_u.columns if "unit" in c.lower() or "qty" in c.lower()), None)
        if not d_col or not s_col:
            diags.append({"Entity": unit, "Category": cat, "Sheet Status": f"⚠️ '{matched}' Missing Cols", "Last Date Available": "—", "Last Non-Zero Sales Date": "—", "Rows": len(df_u), "Total Sheet Sales": 0.0})
            continue
        df_u["Date"] = parse_dates(df_u[d_col])
        df_u = df_u.dropna(subset=["Date"]).copy()
        df_u["Sales_INR"] = clean_num(df_u[s_col]).fillna(0.0)
        df_u["Sales_Units"] = clean_num(df_u[u_col]).fillna(0.0) if u_col else 0.0
        df_u["Unit Name"], df_u["Category"], df_u["YearMonth"], df_u["Day"] = unit, cat, df_u["Date"].dt.strftime("%Y-%m"), df_u["Date"].dt.day

        last_dt = df_u["Date"].max().strftime("%d %b %Y") if not df_u.empty else "—"
        nz_df = df_u[df_u["Sales_INR"] > 0]
        last_nz_dt = nz_df["Date"].max().strftime("%d %b %Y") if not nz_df.empty else "No Sales > 0"
        diags.append({"Entity": unit, "Category": cat, "Sheet Status": f"✅ '{matched}'", "Last Date Available": last_dt, "Last Non-Zero Sales Date": last_nz_dt, "Rows": len(df_u), "Total Sheet Sales": float(df_u["Sales_INR"].sum())})
        frames.append(df_u[["Date", "YearMonth", "Day", "Unit Name", "Category", "Sales_INR", "Sales_Units"]])

    sales_df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["Date", "YearMonth", "Day", "Unit Name", "Category", "Sales_INR", "Sales_Units"])
    inf_yr = int(sales_df["Date"].dt.year.mode().iloc[0]) if not sales_df.empty else datetime.now().year
    tm["Date"] = parse_dates(tm["Date"], fallback_year=inf_yr)
    tm = tm.dropna(subset=["Date"])
    tm["YearMonth"], tm["MonthName"] = tm["Date"].dt.strftime("%Y-%m"), tm["Date"].dt.strftime("%B")
    tm["Sales Target"] = clean_num(tm["Sales Target"]).fillna(0.0)
    tm["Unit Target"] = clean_num(tm["Unit Target"]) if "Unit Target" in tm.columns else np.nan
    return tm, sales_df, pd.DataFrame(diags)

with st.spinner("Syncing live Google Sheets..."):
    tm_df, sales_df, diag_df = load_sheets()

# --- Hero & Filter Strip ---
st.markdown(f'<div class="hero"><div><div class="hero-title">Ruchi Group — Sales & Target Command</div><div class="hero-sub">Manufacturing • Trading • Retail — Multi-entity pacing & revenue intelligence</div></div><div class="hero-badge">🟢 Live Sync • {tm_df["Unit Name"].nunique()} Entities</div></div>', unsafe_allow_html=True)

m_opts = tm_df[["YearMonth", "MonthName"]].drop_duplicates().sort_values("YearMonth", ascending=False)
m_opts["Label"] = np.where(m_opts["MonthName"].duplicated(keep=False), m_opts["MonthName"] + " (" + m_opts["YearMonth"].str[:4] + ")", m_opts["MonthName"])
m_map = dict(zip(m_opts["Label"], m_opts["YearMonth"]))

with st.container(border=True):
    c1, c2, c3, c4, c5 = st.columns([1.3, 1.4, 1.6, 2.3, 0.9])
    with c1:
        sel_m_lbl = st.selectbox("📅 Month", list(m_map.keys()), index=0)
        sel_ym = m_map[sel_m_lbl]
    sel_yr, sel_mo = map(int, sel_ym.split("-"))
    days_in_mo = calendar.monthrange(sel_yr, sel_mo)[1]
    m_sales = sales_df[sales_df["YearMonth"] == sel_ym].copy()
    nz_days = m_sales.loc[m_sales["Sales_INR"] > 0, "Day"]
    now = datetime.now()
    def_cut = min(now.day, days_in_mo) if (sel_yr, sel_mo) == (now.year, now.month) else (int(nz_days.max()) if not nz_days.empty else days_in_mo)

    with c2:
        sel_cat = st.selectbox("🏷️ Category", ["All Categories"] + CATEGORIES, index=0)
    with c3:
        avail_units_df = tm_df[tm_df["YearMonth"] == sel_ym]
        if sel_cat != "All Categories":
            avail_units_df = avail_units_df[avail_units_df["Category"] == sel_cat]
        sel_unit = st.selectbox("🏢 Entity", ["All Entities"] + avail_units_df["Unit Name"].tolist())
    with c4:
        cutoff = st.slider(f"⏱️ Cut-Off Day (Day 1 to Day {days_in_mo})", 1, days_in_mo, def_cut)
    with c5:
        st.write("")
        if st.button("🔄 Sync", use_container_width=True, type="primary"):
            st.cache_data.clear()
            st.rerun()

# --- Compute Full-Month Summary Across All Entities First (For Category Cards) ---
all_m_targets = tm_df[tm_df["YearMonth"] == sel_ym].copy()
all_rows = []
for _, r in all_m_targets.iterrows():
    u, cat, mt = r["Unit Name"], r["Category"], float(r["Sales Target"])
    ut = float(r["Unit Target"]) if pd.notna(r["Unit Target"]) else np.nan
    us = m_sales[m_sales["Unit Name"] == u]
    uc = us[us["Day"] <= cutoff]
    ach_c, ach_f = float(uc["Sales_INR"].sum()), float(us["Sales_INR"].sum())
    exp_c = (mt / days_in_mo) * cutoff
    pace = (ach_c / exp_c * 100) if exp_c > 0 else 0.0
    full_p = (ach_f / mt * 100) if mt > 0 else 0.0
    u_c = float(uc["Sales_Units"].sum()) if pd.notna(ut) else np.nan
    u_f = float(us["Sales_Units"].sum()) if pd.notna(ut) else np.nan
    exp_u = (ut / days_in_mo) * cutoff if pd.notna(ut) else np.nan
    u_pace = (u_c / exp_u * 100) if (pd.notna(exp_u) and exp_u > 0) else np.nan
    all_rows.append({"Unit": u, "Category": cat, "M_Target": mt, "Exp_C": exp_c, "Ach_C": ach_c, "Var": ach_c - exp_c, "Pace": pace, "Ach_F": ach_f, "Full_P": full_p, "U_Target": ut, "Exp_U": exp_u, "Ach_U": u_c, "U_Pace": u_pace, "Full_U": u_f})

full_sdf = pd.DataFrame(all_rows)

# Apply Category & Entity Filters
sdf = full_sdf.copy()
if sel_cat != "All Categories":
    sdf = sdf[sdf["Category"] == sel_cat]
if sel_unit != "All Entities":
    sdf = sdf[sdf["Unit"] == sel_unit]

g_mt, g_exp, g_ach = sdf["M_Target"].sum(), sdf["Exp_C"].sum(), sdf["Ach_C"].sum()
g_var = g_ach - g_exp
g_pace = (g_ach / g_exp * 100) if g_exp > 0 else 0.0
g_full = sdf["Ach_F"].sum()
g_full_p = (g_full / g_mt * 100) if g_mt > 0 else 0.0
rem_days = max(0, days_in_mo - cutoff)
req_rr = max(0.0, g_mt - g_ach) / rem_days if rem_days > 0 else 0.0

# --- Top 5 KPI Cards ---
b_hex, p_cls, st_txt = status_meta(g_pace)
fb_hex, fp_cls, _ = status_meta(g_full_p)
v_cls = "p-green" if g_var >= 0 else "p-red"
scope_lbl = sel_unit if sel_unit != "All Entities" else (sel_cat if sel_cat != "All Categories" else "Group Total")

k1, k2, k3, k4, k5 = st.columns(5)
k1.markdown(f'<div class="kpi-card"><div class="kpi-lbl">{scope_lbl} Target ({sel_m_lbl})</div><div class="kpi-val">{fmt_inr(g_mt)}</div><div class="pill p-slate">Avg: {fmt_inr(g_mt/days_in_mo)}/day</div><div class="track"><div class="fill" style="width:100%;background:#1E3A8A;"></div></div></div>', unsafe_allow_html=True)
k2.markdown(f'<div class="kpi-card"><div class="kpi-lbl">Expected (Day 1–{cutoff})</div><div class="kpi-val">{fmt_inr(g_exp)}</div><div class="pill p-slate">{cutoff}/{days_in_mo} days ({cutoff/days_in_mo*100:.0f}%)</div><div class="track"><div class="fill" style="width:{cutoff/days_in_mo*100:.1f}%;background:#64748B;"></div></div></div>', unsafe_allow_html=True)
k3.markdown(f'<div class="kpi-card"><div class="kpi-lbl">Achieved (Day 1–{cutoff})</div><div class="kpi-val">{fmt_inr(g_ach)}</div><div class="pill {v_cls}">{fmt_inr_s(g_var)} vs Expected</div><div class="track"><div class="fill" style="width:{min(100,g_pace):.1f}%;background:{b_hex};"></div></div></div>', unsafe_allow_html=True)
k4.markdown(f'<div class="kpi-card"><div class="kpi-lbl">Pro-Rata Pace (Day {cutoff})</div><div class="kpi-val">{g_pace:.1f}%</div><div class="pill {p_cls}">{st_txt} • {fmt_inr(g_ach/cutoff)}/day</div><div class="track"><div class="fill" style="width:{min(100,g_pace):.1f}%;background:{b_hex};"></div></div></div>', unsafe_allow_html=True)
rem_lbl = f"Need {fmt_inr(req_rr)}/day ({rem_days}d left)" if rem_days > 0 else "Month Complete"
k5.markdown(f'<div class="kpi-card"><div class="kpi-lbl">Full Month Achieved</div><div class="kpi-val">{fmt_inr(g_full)}</div><div class="pill {fp_cls}">{g_full_p:.1f}% • {rem_lbl}</div><div class="track"><div class="fill" style="width:{min(100,g_full_p):.1f}%;background:{fb_hex};"></div></div></div>', unsafe_allow_html=True)

# --- Revenue by Business Category Strip ---
st.markdown(f"<div style='font-size:0.84rem;font-weight:700;color:#475569;margin:14px 0 6px 2px;'>REVENUE BY BUSINESS CATEGORY (DAY 1 TO DAY {cutoff})</div>", unsafe_allow_html=True)
tot_group_ach = full_sdf["Ach_C"].sum()
cat_cols = st.columns(3)
cat_icons = {"Manufacturing": "🏭", "Trading": "📦", "Retail": "🏪"}
cat_accents = {"Manufacturing": "#1E3A8A", "Trading": "#0D9488", "Retail": "#7C3AED"}

for idx, cat_name in enumerate(CATEGORIES):
    cdf = full_sdf[full_sdf["Category"] == cat_name]
    c_ach = cdf["Ach_C"].sum()
    c_exp = cdf["Exp_C"].sum()
    c_mt = cdf["M_Target"].sum()
    c_full = cdf["Ach_F"].sum()
    c_pace = (c_ach / c_exp * 100) if c_exp > 0 else 0.0
    c_share = (c_ach / tot_group_ach * 100) if tot_group_ach > 0 else 0.0
    _, c_pill, _ = status_meta(c_pace)
    with cat_cols[idx]:
        st.markdown(f"""
        <div class="cat-card" style="border-left-color:{cat_accents[cat_name]};">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:0.88rem;font-weight:800;color:#1E293B;">{cat_icons[cat_name]} {cat_name}</span>
                <span class="pill p-blue" style="margin:0;">{c_share:.1f}% of Total Revenue</span>
            </div>
            <div style="font-size:1.38rem;font-weight:800;color:#0F172A;margin-top:6px;">{fmt_inr(c_ach)}</div>
            <div style="font-size:0.78rem;color:#64748B;margin-top:3px;">
                Target: <b>{fmt_inr(c_mt)}</b> • Expected: <b>{fmt_inr(c_exp)}</b> • Full Mo: <b>{fmt_inr(c_full)}</b>
            </div>
            <span class="pill {c_pill}">{c_pace:.1f}% Pro-Rata Pace</span>
        </div>
        """, unsafe_allow_html=True)

st.write("")

# --- Tabs ---
t1, t2, t3, t4, t5 = st.tabs(["📊 Executive Comparison", "🗂️ Entity Scorecards", "📈 Daily Velocity", "🏭 Volume Targets", "📋 Ledger & Export"])

with t1:
    cl, cr = st.columns([1.75, 1.25])
    with cl:
        with st.container(border=True):
            st.markdown(f"**Expected vs. Achieved Sales by Entity (Day 1–{cutoff})**")
            ss = sdf.sort_values("Ach_C", ascending=True)
            fig = go.Figure()
            fig.add_trace(go.Bar(y=ss["Unit"], x=ss["Exp_C"], orientation="h", name="Expected", marker_color="#CBD5E1", customdata=[fmt_inr(v) for v in ss["Exp_C"]], hovertemplate="<b>%{y}</b><br>Expected: %{customdata}<extra></extra>"))
            fig.add_trace(go.Bar(y=ss["Unit"], x=ss["Ach_C"], orientation="h", name="Achieved", marker_color="#1E3A8A", customdata=[fmt_inr(v) for v in ss["Ach_C"]], hovertemplate="<b>%{y}</b><br>Achieved: %{customdata}<extra></extra>"))
            fig.update_layout(barmode="group", height=410, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=1.05))
            st.plotly_chart(fig, use_container_width=True)
    with cr:
        with st.container(border=True):
            st.markdown(f"**Category Revenue Split (Day 1–{cutoff})**")
            cat_pie = full_sdf.groupby("Category", as_index=False)["Ach_C"].sum()
            cat_pie = cat_pie[cat_pie["Ach_C"] > 0]
            if not cat_pie.empty:
                fig_p = px.pie(cat_pie, names="Category", values="Ach_C", hole=0.56, color="Category", color_discrete_map=cat_accents)
                fig_p.update_traces(textinfo="percent+label", customdata=[fmt_inr(v) for v in cat_pie["Ach_C"]], hovertemplate="<b>%{label}</b><br>%{customdata} (%{percent})<extra></extra>")
                fig_p.update_layout(height=410, margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
                st.plotly_chart(fig_p, use_container_width=True)

    with st.container(border=True):
        st.markdown(f"**Performance Matrix — {sel_m_lbl} (Day 1 to Day {cutoff})**")
        tbl = pd.DataFrame({"Entity": sdf["Unit"], "Category": sdf["Category"], "Monthly Target": sdf["M_Target"].map(fmt_inr), f"Expected (Day 1–{cutoff})": sdf["Exp_C"].map(fmt_inr), f"Achieved (Day 1–{cutoff})": sdf["Ach_C"].map(fmt_inr), "Variance": sdf["Var"].map(fmt_inr_s), "Pace %": sdf["Pace"], "Full Month": sdf["Ach_F"].map(fmt_inr), "Full %": sdf["Full_P"]})
        st.dataframe(tbl, column_config={"Pace %": st.column_config.ProgressColumn("Pro-Rata Pace", format="%.1f%%", min_value=0, max_value=120), "Full %": st.column_config.ProgressColumn("Full Month %", format="%.1f%%", min_value=0, max_value=120)}, use_container_width=True, hide_index=True)

with t2:
    cols = st.columns(3)
    for i, r in sdf.reset_index(drop=True).iterrows():
        uh, up, ub = status_meta(r["Pace"])
        vc = "#15803D" if r["Var"] >= 0 else "#B91C1C"
        with cols[i % 3]:
            st.markdown(f'<div class="u-card"><div class="u-head"><div><div class="u-title">{r["Unit"]}</div><div style="font-size:0.74rem;color:#64748B;font-weight:600;">{r["Category"]}</div></div><span class="pill {up}" style="margin:0;">{r["Pace"]:.1f}% • {ub}</span></div><div class="track" style="margin:4px 0 8px 0;"><div class="fill" style="width:{min(100,r["Pace"]):.1f}%;background:{uh};"></div></div><div class="u-grid"><div><div class="u-lbl">Monthly Target</div><div class="u-val">{fmt_inr(r["M_Target"])}</div></div><div><div class="u-lbl">Expected (Day 1–{cutoff})</div><div class="u-val">{fmt_inr(r["Exp_C"])}</div></div><div><div class="u-lbl">Achieved (Day 1–{cutoff})</div><div class="u-val" style="color:#1E3A8A;">{fmt_inr(r["Ach_C"])}</div></div><div><div class="u-lbl">Variance</div><div class="u-val" style="color:{vc};">{fmt_inr_s(r["Var"])}</div></div></div></div>', unsafe_allow_html=True)

with t3:
    fd = m_sales[m_sales["Unit Name"].isin(sdf["Unit"])].groupby("Day", as_index=False)["Sales_INR"].sum()
    pdf = pd.DataFrame({"Day": range(1, days_in_mo + 1)}).merge(fd, on="Day", how="left").fillna({"Sales_INR": 0.0})
    pdf["Cum"], pdf["TargetLine"] = pdf["Sales_INR"].cumsum(), (g_mt / days_in_mo) * pdf["Day"]
    v1, v2 = st.columns([1.4, 1])
    with v1:
        with st.container(border=True):
            st.markdown("**Cumulative Sales Trajectory vs. Target Pace**")
            fl = go.Figure()
            fl.add_trace(go.Scatter(x=pdf["Day"], y=pdf["Cum"], mode="lines+markers", fill="tozeroy", fillcolor="rgba(30,58,138,0.1)", name="Cumulative", line=dict(color="#1E3A8A", width=3), customdata=[fmt_inr(v) for v in pdf["Cum"]], hovertemplate="Day %{x}: <b>%{customdata}</b><extra></extra>"))
            fl.add_trace(go.Scatter(x=pdf["Day"], y=pdf["TargetLine"], mode="lines", name="Target Pace", line=dict(color="#F59E0B", width=2.5, dash="dash"), customdata=[fmt_inr(v) for v in pdf["TargetLine"]], hovertemplate="Day %{x}: <b>%{customdata}</b><extra></extra>"))
            fl.add_vline(x=cutoff, line_dash="dot", line_color="#16A34A", annotation_text=f"Day {cutoff}")
            fl.update_layout(height=370, plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified", margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fl, use_container_width=True)
    with v2:
        with st.container(border=True):
            st.markdown("**Daily Sales Velocity**")
            fb = go.Figure(go.Bar(x=pdf["Day"], y=pdf["Sales_INR"], marker_color=np.where(pdf["Day"] <= cutoff, "#2563EB", "#CBD5E1"), customdata=[fmt_inr(v) for v in pdf["Sales_INR"]], hovertemplate="Day %{x}: <b>%{customdata}</b><extra></extra>"))
            fb.add_hline(y=g_mt / days_in_mo, line_dash="dash", line_color="#DC2626")
            fb.update_layout(height=370, plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fb, use_container_width=True)

with t4:
    with st.container(border=True):
        uv = sdf[sdf["U_Target"].notna()]
        if not uv.empty:
            st.dataframe(pd.DataFrame({"Entity": uv["Unit"], "Category": uv["Category"], "Unit Target": uv["U_Target"].map(fmt_u), f"Expected (Day 1–{cutoff})": uv["Exp_U"].map(fmt_u), f"Achieved (Day 1–{cutoff})": uv["Ach_U"].map(fmt_u), "Volume Pace": uv["U_Pace"], "Full Month Units": uv["Full_U"].map(fmt_u)}), column_config={"Volume Pace": st.column_config.ProgressColumn("Volume Pace %", format="%.1f%%", min_value=0, max_value=120)}, use_container_width=True, hide_index=True)
        else:
            st.info("No physical unit targets configured for this selection.")

with t5:
    with st.container(border=True):
        lv = m_sales[m_sales["Unit Name"].isin(sdf["Unit"])].sort_values(["Date", "Unit Name"], ascending=[False, True])
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            sdf.to_excel(w, index=False, sheet_name="Summary")
            lv.drop(columns=["YearMonth", "Day"], errors="ignore").to_excel(w, index=False, sheet_name="Daily_Ledger")
        st.download_button("📥 Export Excel Report (.xlsx)", data=buf.getvalue(), file_name=f"Ruchi_Group_{sel_m_lbl}_Day{cutoff}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
        st.dataframe(pd.DataFrame({"Date": lv["Date"].dt.strftime("%d %b %Y"), "Entity": lv["Unit Name"], "Category": lv["Category"], "Sales Value (₹)": lv["Sales_INR"].map(fmt_inr_d), "Sales Units": lv["Sales_Units"].map(fmt_u_d)}), use_container_width=True, hide_index=True)

# --- Collapsible Log: Last Date of Data Available per Entity ---
with st.expander("📋 Entity Data Freshness & Sheet Sync Log (Last Available Date per Entity)", expanded=False):
    d_fmt = diag_df.copy()
    d_fmt["Total Sheet Sales"] = d_fmt["Total Sheet Sales"].map(fmt_inr_d)
    st.dataframe(d_fmt, use_container_width=True, hide_index=True)
