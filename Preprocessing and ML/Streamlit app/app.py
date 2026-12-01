"""Retention signal: a live churn-scoring app for the Telco churn project.

Run:  streamlit run app.py
Needs, in this folder: churn_model.pkl and churn_model_metadata.json
Optional (unlocks real customers, the live monitor, the lab and the galaxy): Telco_Customer_Churn_Preprocessed.csv
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Retention signal", page_icon="📶", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&display=swap');
h1, h2, h3, h4 { font-family: 'Bricolage Grotesque', system-ui, sans-serif !important; letter-spacing: -0.01em; }
.block-container { padding-top: 2rem; max-width: 1400px; }
section[data-testid="stSidebar"] { border-right: 1px solid rgba(128, 128, 128, 0.25); }

/* dashboard cards (the Customer tab) */
[class*="st-key-card_"] { background: __CARD_BG__; border: __CARD_BORDER__; border-radius: 10px; box-shadow: __CARD_SHADOW__; padding: 16px 20px; }
.st-key-card_hero, .st-key-card_flag { min-height: 330px; }
.st-key-card_why, .st-key-card_levers { min-height: 440px; }
.st-key-card_galaxy { min-height: 520px; }
.ctitle { font-family: 'Bricolage Grotesque', system-ui, sans-serif; font-size: 18px; font-weight: 700; text-align: center; margin-bottom: 12px; }
.note { font-size: 12px; opacity: .7; margin-top: 10px; }

/* live pill next to the title */
.head { display: flex; align-items: baseline; gap: 14px; }
.live { font-size: 13px; display: flex; align-items: center; gap: 6px; }
.dot { width: 9px; height: 9px; border-radius: 50%; background: #D62839; animation: blink 1.4s infinite; display: inline-block; }

/* bars that grow in every time the numbers change */
.drow { display: grid; grid-template-columns: minmax(130px, 40%) 1fr; gap: 10px; align-items: center; font-size: 13px; margin-bottom: 11px; }
.dtrack { display: flex; align-items: center; gap: 8px; }
.dwrap { flex: 1; min-width: 0; }
.dtrack b { font-size: 12px; min-width: 38px; }
.dbar { height: 16px; border-radius: 4px; transform-origin: left; animation: grow 1s ease-out both; }
.flagwrap { position: relative; margin: 46px 4px 10px; }
.flagtrack { height: 16px; border-radius: 8px; background: rgba(128, 128, 128, .25); overflow: hidden; }
.flagtick { position: absolute; top: -8px; bottom: -8px; width: 2px; background: currentColor; opacity: .8; z-index: 2; }
.flagtick span { position: absolute; top: -20px; left: 50%; transform: translateX(-50%); font-size: 12px; white-space: nowrap; }
.flagtext { text-align: center; font-size: 14px; }
.chipres { display: flex; align-items: center; gap: 12px; margin-top: 12px; padding: 10px 14px; border-radius: 8px; background: rgba(14, 124, 134, .15); }
.chipres b { font-family: 'Bricolage Grotesque', system-ui, sans-serif; font-size: 22px; white-space: nowrap; }
.chipres span { font-size: 13px; }


@keyframes grow { 0% { transform: scaleX(0); } 100% { transform: scaleX(1); } }
@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: .3; } }
@media (prefers-reduced-motion: reduce) { .dbar, .dot { animation: none; } }
</style>
"""

HERE = Path(__file__).parent
if not ((HERE / "churn_model.pkl").exists() and (HERE / "churn_model_metadata.json").exists()):
    st.error("Put churn_model.pkl and churn_model_metadata.json in the same folder as app.py, then reload.")
    st.stop()

# Imported after the file check because core.py loads the model as soon as it is imported.
import ui_about  # noqa: E402
import ui_batch  # noqa: E402
import ui_customer  # noqa: E402
import ui_lab  # noqa: E402
import ui_live  # noqa: E402
from core import theme_type  # noqa: E402

dark = theme_type() == "dark"
st.markdown(
    CSS.replace("__CARD_BG__", "rgba(255, 255, 255, 0.05)" if dark else "#FFFFFF")
    .replace("__CARD_BORDER__", "1px solid rgba(255, 255, 255, 0.12)" if dark else "1px solid rgba(20, 33, 61, 0.06)")
    .replace("__CARD_SHADOW__", "none" if dark else "0 1px 3px rgba(20, 33, 61, 0.12)"),
    unsafe_allow_html=True,
)

# The customer controls live in the sidebar and stay put on every tab.
with st.sidebar:
    ui_customer.sidebar()

st.markdown('<div class="head"><h1 style="margin:0">Retention signal</h1><span class="live"><i class="dot"></i>Live</span></div>',
            unsafe_allow_html=True)
st.caption("Score a customer, watch the model work on real data, and see exactly how it was built. "
           "The sidebar controls feed the Customer tab.")

tab_customer, tab_live, tab_lab, tab_batch, tab_about = st.tabs(
    ["Customer", "Live monitor", "Model lab", "Batch scoring", "About the model"])
with tab_customer:
    ui_customer.render()
with tab_live:
    ui_live.render()
with tab_lab:
    ui_lab.render()
with tab_batch:
    ui_batch.render()
with tab_about:
    ui_about.render()
