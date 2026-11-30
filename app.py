import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="Daily Business Dashboard", layout="wide")

# 1. Password Protection (Uses st.secrets["app_password"])
if "authenticated" not in st.session_state:
  st.session_state.authenticated = False

if not st.session_state.authenticated:
  pwd = st.text_input("Enter Dashboard Password", type="password")
  if st.button("Login"):
    if pwd == st.secrets["app_password"]:
      st.session_state.authenticated = True
      st.rerun()
    else:
      st.error("Incorrect password")
  st.stop()

# 2. Connect to Private Google Sheet
conn = st.connection("gsheets", type=GSheetsConnection)


def load_data():
  # ttl="5m" refreshes automatically every 5 minutes; adjust as needed
  df = conn.read(worksheet="MasterData", ttl="5m")
  df.columns = df.columns.str.strip()
  return df


# Sidebar Controls for Instant Sync
with st.sidebar:
  st.header("Data Sync")
  if st.button("🔄 Refresh Sheet Data Now", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

df = load_data()

# 3. Dashboard Visuals & KPIs
st.title("Live Business Performance Dashboard")
st.dataframe(df, use_container_width=True)