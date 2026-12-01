"""Shared pieces for every section: loading, scoring, explanations and small helpers.

This file only defines things. The screens live in ui_*.py and are put together in app.py.
"""
import html
import inspect
import json
import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from catboost import Pool
from sklearn.model_selection import train_test_split

HERE = Path(__file__).parent
MODEL_FILE = HERE / "churn_model.pkl"
META_FILE = HERE / "churn_model_metadata.json"
DATA_FILES = ["Telco_Customer_Churn_Preprocessed.csv", "Telco-Customer-Churn.csv"]

# Palette. Change these four to re-colour the whole app.
INK, TEAL, AMBER, ALARM = "#14213D", "#0E7C86", "#E8A23A", "#D62839"
NEUTRAL = "rgba(128, 128, 128, 0.7)"

ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"]
FRIENDLY = {
    "tenure": "Months with company", "MonthlyCharges": "Monthly bill", "TotalCharges": "Total paid so far",
    "InternetService": "Internet", "PaymentMethod": "Payment method", "PaperlessBilling": "Paperless billing",
    "SeniorCitizen": "Senior citizen", "OnlineSecurity": "Online security", "OnlineBackup": "Online backup",
    "DeviceProtection": "Device protection", "TechSupport": "Tech support", "StreamingTV": "Streaming TV",
    "StreamingMovies": "Streaming movies", "PhoneService": "Phone service", "MultipleLines": "Multiple lines",
    "gender": "Gender", "Partner": "Partner", "Dependents": "Dependents", "Contract": "Contract",
}

PRESETS = {
    "Fresh fiber line": dict(
        gender="Male", SeniorCitizen=0, Partner="No", Dependents="No", tenure=4, PhoneService="Yes",
        MultipleLines="No", InternetService="Fiber optic", OnlineSecurity="No", OnlineBackup="No",
        DeviceProtection="No", TechSupport="No", StreamingTV="Yes", StreamingMovies="Yes",
        Contract="Month-to-month", PaperlessBilling="Yes", PaymentMethod="Electronic check",
        MonthlyCharges=89.95, TotalCharges=None),
    "Settled two-year DSL": dict(
        gender="Female", SeniorCitizen=0, Partner="Yes", Dependents="Yes", tenure=58, PhoneService="Yes",
        MultipleLines="No", InternetService="DSL", OnlineSecurity="Yes", OnlineBackup="Yes",
        DeviceProtection="Yes", TechSupport="Yes", StreamingTV="No", StreamingMovies="No",
        Contract="Two year", PaperlessBilling="No", PaymentMethod="Bank transfer (automatic)",
        MonthlyCharges=62.4, TotalCharges=None),
    "Senior on a high bill": dict(
        gender="Female", SeniorCitizen=1, Partner="No", Dependents="No", tenure=14, PhoneService="Yes",
        MultipleLines="Yes", InternetService="Fiber optic", OnlineSecurity="No", OnlineBackup="No",
        DeviceProtection="Yes", TechSupport="No", StreamingTV="Yes", StreamingMovies="Yes",
        Contract="Month-to-month", PaperlessBilling="Yes", PaymentMethod="Electronic check",
        MonthlyCharges=104.5, TotalCharges=None),
}


# ----------------------------------------------------------------------------
# Streamlit version helpers
# ----------------------------------------------------------------------------
def _streamlit_version():
    m = re.match(r"(\d+)\.(\d+)", st.__version__)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def _stretch(fn):
    """Full-width kwarg that works on both older and newer Streamlit versions.

    Old versions use use_container_width=True. From about 1.50 on, width="stretch" replaces it
    (some older functions already had a different, numeric width argument, so the version matters).
    """
    new_style = _streamlit_version() >= (1, 50) and "width" in inspect.signature(fn).parameters
    return {"width": "stretch"} if new_style else {"use_container_width": True}


CHART_KW = _stretch(st.plotly_chart)
BTN_KW = _stretch(st.button)
DF_KW = _stretch(st.dataframe)
DL_KW = _stretch(st.download_button)


def embed(html_str: str, height: int):
    """st.iframe on current Streamlit, components.html on older versions."""
    if hasattr(st, "iframe"):
        st.iframe(html_str, height=height)
    else:
        import streamlit.components.v1 as components

        components.html(html_str, height=height)


def run_fragment(fn, run_every=None):
    """Run fn as a fragment (reruns on its own, optionally on a timer). Plain call on very old versions."""
    frag = getattr(st, "fragment", None) or getattr(st, "experimental_fragment", None)
    if frag is None:
        return fn()
    try:
        wrapped = frag(run_every=run_every)(fn)
    except TypeError:  # older fragment without run_every
        wrapped = frag(fn)
    return wrapped()


def style(fig, **kw):
    """Shared chart look; anything passed in kw overrides the defaults."""
    base = dict(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(size=13),
        margin=dict(l=0, r=50, t=10, b=0),
    )
    fig.update_layout(**{**base, **kw})
    return fig


# ----------------------------------------------------------------------------
# Model
# ----------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading model")
def _load_model():
    art = joblib.load(MODEL_FILE)
    meta = json.loads(META_FILE.read_text(encoding="utf-8"))
    pipe = art["model"]
    pre, cb = pipe.named_steps["preprocessor"], pipe.named_steps["model"]
    num_cols = list(pre.transformers_[0][2])
    cat_cols = list(pre.transformers_[1][2])
    enc = pre.named_transformers_["cat"].named_steps["onehot"]
    return {
        "pipe": pipe, "pre": pre, "cb": cb,
        "thr": float(art["threshold"]), "feats": list(art["features"]),
        "num_cols": num_cols, "cat_cols": cat_cols,
        "cats": {c: [str(v) for v in vals] for c, vals in zip(cat_cols, enc.categories_)},
        # original feature name for every column the model sees after encoding
        "groups": num_cols + [c for c, vals in zip(cat_cols, enc.categories_) for _ in vals],
        "meta": meta,
    }


M = _load_model()
THR, FEATS, CATS = M["thr"], M["feats"], M["cats"]


def score_rows(df: pd.DataFrame) -> np.ndarray:
    return M["pipe"].predict_proba(df[FEATS])[:, 1]


def shap_table(df: pd.DataFrame):
    """SHAP contribution per original feature (log-odds) for every row, plus the model's base value."""
    X = M["pre"].transform(df[FEATS])
    X = X.toarray() if hasattr(X, "toarray") else np.asarray(X)
    sv = M["cb"].get_feature_importance(Pool(X), type="ShapValues")
    S = pd.DataFrame(sv[:, :-1]).T.groupby(M["groups"]).sum().T
    S.index = df.index
    return S, float(sv[0, -1])


def explain(row: dict):
    S, base = shap_table(pd.DataFrame([row]))
    return S.iloc[0], base


# ----------------------------------------------------------------------------
# Data: the 20% of customers the model never trained on
# ----------------------------------------------------------------------------
def data_path():
    return next((p for folder in (HERE, HERE / "data") for f in DATA_FILES if (p := folder / f).exists()), None)


@st.cache_data(show_spinner="Rebuilding the unseen test split")
def _load_unseen(path: str, mtime: float):
    """Rebuild the exact test split from the notebook (same seed, same stratification)."""
    df = pd.read_csv(path)
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"].astype(str).str.strip(), errors="coerce")
    df = df[df["Churn"].isin(["Yes", "No"])].copy()
    X = df.drop(columns=["Churn", "customerID"], errors="ignore")
    y = df["Churn"].map({"No": 0, "Yes": 1}).astype(int)
    _, X_te, _, y_te = train_test_split(X, y, test_size=0.20, stratify=y, random_state=M["meta"]["random_state"])
    te = X_te.copy()
    te["customerID"] = df["customerID"].loc[X_te.index] if "customerID" in df else X_te.index.astype(str)
    te["churned"] = y_te
    te["score"] = score_rows(te)
    return te


def get_test():
    p = data_path()
    return _load_unseen(str(p), p.stat().st_mtime) if p else None


@st.cache_data(show_spinner="Computing SHAP values for the unseen customers")
def test_shap(mtime: float):
    te = get_test()
    S, base = shap_table(te)
    return S, base


def test_shap_table():
    p = data_path()
    return test_shap(p.stat().st_mtime) if p else None


def metrics_at(y, p, t: float) -> dict:
    """Confusion counts and the usual rates for a flag line t."""
    y = np.asarray(y).astype(int)
    pred = np.asarray(p) >= t
    tp, fp = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum())
    fn, tn = int((~pred & (y == 1)).sum()), int((~pred & (y == 0)).sum())
    n = len(y)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return dict(
        tp=tp, fp=fp, fn=fn, tn=tn, precision=prec, recall=rec,
        f1=2 * prec * rec / (prec + rec) if prec + rec else 0.0,
        accuracy=(tp + tn) / n if n else 0.0, flagged_share=(tp + fp) / n if n else 0.0,
    )


def split_check(te: pd.DataFrame):
    """Does the rebuilt split reproduce the notebook's test recall? Returns (ok, recall)."""
    rec = metrics_at(te["churned"], te["score"], THR)["recall"]
    return abs(rec - M["meta"]["test_metrics"]["Recall"]) < 1e-3, rec


# ----------------------------------------------------------------------------
# Display helpers
# ----------------------------------------------------------------------------
def shown(row: dict, feature: str) -> str:
    v = row[feature]
    if not isinstance(v, str) and pd.isna(v):
        return "unknown"
    if feature == "tenure":
        return f"{int(v)} months"
    if feature == "MonthlyCharges":
        return f"${v:,.2f}"
    if feature == "TotalCharges":
        return "unknown" if pd.isna(v) else f"${v:,.0f}"
    if feature == "SeniorCitizen":
        return "Yes" if v else "No"
    return str(v)


def label_for(row: dict, feature: str) -> str:
    return f"{FRIENDLY.get(feature, feature)}: {shown(row, feature)}"


# ----------------------------------------------------------------------------
# Look and feel helpers
# ----------------------------------------------------------------------------
def theme_type() -> str:
    """'light' or 'dark', whichever theme the browser is showing (light when unknown)."""
    try:
        t = st.context.theme.type
    except Exception:  # older Streamlit, or no theme info yet
        t = None
    if t in ("light", "dark"):
        return t
    return st.get_option("theme.base") or "light"


def card(key: str):
    """A dashboard card. Styled by CSS through its key; falls back to a bordered box on old versions."""
    try:
        return st.container(key=f"card_{key}")
    except TypeError:
        return st.container(border=True)


def card_title(text: str):
    st.markdown(f'<div class="ctitle">{esc(text)}</div>', unsafe_allow_html=True)


def esc(text) -> str:
    """HTML-escape, and keep $ from being read as math by st.markdown."""
    return html.escape(str(text)).replace("$", "&#36;")
