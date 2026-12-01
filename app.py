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
.kpi-lbl { font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: #64748B; margin-bottom: 5px; }
.kpi-val { font-size: 1.48rem; font-weight: 800; color: #0F172A; letter-spacing: -0.02em; }
.pill { font-size: 0.8rem; font-weight: 600; margin-top: 8px; display: inline-block; padding: 3px 9px; border-radius: 999px; }
.p-green { background: #DCFCE7; color: #15803D; }
.p-amber { background: #FEF3C7; color: #B45309; }
.p-red   { background: #FEE2E2; color: #B91C1C; }
.p-slate { background: #F1F5F9; color: #475569; }
.track { width: 100%; height: 7px; background: #E2E8F0; border-radius: 999px; overflow: hidden; margin-top: 10px; }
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

# --- Indian Number Formatter ---
def fmt_ind(val, dec=0, prefix="", plus=False):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "—"
    sign = "-" if val < 0 else ("+" if (plus and val > 0) else "")
    fixed = f"{abs(float(val)):.{dec}f}"
    ip, dp = (fixed.split(".")[0], "." + fixed.split(".")[1]) if "." in fixed else (fixed, "")
    if
