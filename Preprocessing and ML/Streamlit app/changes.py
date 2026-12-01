"""Compare two scored versions of a customer file and find who changed state.

Used by Batch scoring (upload a new version) and by the file watcher (save the file in Excel).
"""
import io

import numpy as np
import pandas as pd
import streamlit as st

from core import FEATS, FRIENDLY, THR, get_test

STAY, LEAVE = "Likely to stay", "Likely to leave"


def read_table(src, name: str) -> pd.DataFrame:
    """Read a CSV or an Excel file (.xlsx, first sheet) into a DataFrame."""
    low = str(name).lower()
    if low.endswith((".xlsx", ".xlsm")):
        return pd.read_excel(src, engine="openpyxl")
    if low.endswith(".xls"):
        raise ValueError("Old .xls files are not supported. Save the file as .xlsx or .csv first.")
    return pd.read_csv(src)


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


def sample_frame(n_extra: int = 5) -> pd.DataFrame:
    """A small file to play with: three preset customers plus real unseen ones spread from safe to risky."""
    from core import PRESETS

    rows = []
    for i, (_, r) in enumerate(PRESETS.items(), start=1):
        r = dict(r)
        r["TotalCharges"] = round(r["tenure"] * r["MonthlyCharges"], 2)
        rows.append({"customerID": f"EXAMPLE-{i}", **r})
    demo = demo_flip()
    if demo is not None:
        rows.append({"customerID": "DEMO-FLIP", **demo[0]})
    out = pd.DataFrame(rows)[["customerID"] + FEATS]
    te = get_test()
    if te is not None and n_extra:
        pick = te.sort_values("score").iloc[np.linspace(0, len(te) - 1, n_extra).astype(int)]
        extra = pick[["customerID"] + FEATS].copy()
        out = pd.concat([out, extra], ignore_index=True)
    return out


def _keyed(df: pd.DataFrame) -> pd.DataFrame:
    """Index a scored frame by customerID when it is usable, else by row number."""
    if "customerID" in df.columns and df["customerID"].notna().all() and df["customerID"].is_unique:
        keys = df["customerID"].astype(str)
    else:
        keys = pd.Series([f"Row {i + 1}" for i in range(len(df))], index=df.index)
    out = df.copy()
    out.index = pd.Index(keys.values, name="key")
    return out


def _fmt(v) -> str:
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        return "empty" if np.isnan(v) else (str(int(v)) if float(v).is_integer() else f"{v:.2f}")
    return str(v)


def _edits(before: pd.Series, after: pd.Series, limit: int = 3) -> str:
    changed = []
    for f in FEATS:
        b, a = before[f], after[f]
        both_nan = pd.isna(b) and pd.isna(a)
        same = both_nan or (np.isclose(b, a) if isinstance(b, (int, float, np.number)) and isinstance(a, (int, float, np.number)) else b == a)
        if not same:
            changed.append(f"{FRIENDLY.get(f, f)}: {_fmt(b)} to {_fmt(a)}")
    if not changed:
        return ""
    more = f" (+{len(changed) - limit} more)" if len(changed) > limit else ""
    return "; ".join(changed[:limit]) + more


def diff_scored(prev: pd.DataFrame, cur: pd.DataFrame) -> dict:
    """What changed between two scored versions of the same customer file."""
    p, c = _keyed(prev), _keyed(cur)
    common = p.index.intersection(c.index)
    out = {"common": len(common), "added": len(c.index.difference(p.index)), "removed": len(p.index.difference(c.index))}
    if len(common) < 0.5 * max(len(p), len(c)):
        out["mismatch"] = True
        return out
    out["mismatch"] = False
    b, a = p.loc[common], c.loc[common]
    edited = np.zeros(len(common), dtype=bool)
    for f in FEATS:
        bf, af = b[f], a[f]
        if pd.api.types.is_numeric_dtype(bf) and pd.api.types.is_numeric_dtype(af):
            edited |= ~np.isclose(bf.to_numpy(float), af.to_numpy(float), equal_nan=True)
        else:
            edited |= bf.astype(str).to_numpy() != af.astype(str).to_numpy()
    moved_all = np.abs(a["score"].to_numpy() - b["score"].to_numpy()) > 1e-9
    rows = []
    for key in common[edited | moved_all]:
        rb, ra = b.loc[key], a.loc[key]
        edits = _edits(rb, ra)
        up, down = (not rb["flagged"]) and ra["flagged"], rb["flagged"] and (not ra["flagged"])
        rows.append({
            "Customer": key,
            "Before": f"{rb['score']:.2f}, {LEAVE if rb['flagged'] else STAY}",
            "After": f"{ra['score']:.2f}, {LEAVE if ra['flagged'] else STAY}",
            "What changed in the file": edits or "Score moved with no visible edit",
            "move": "up" if up else ("down" if down else "same"),
            "delta": float(ra["score"] - rb["score"]),
        })
    changes = pd.DataFrame(rows, columns=["Customer", "Before", "After", "What changed in the file", "move", "delta"])
    out["changes"] = changes
    out["up"] = changes[changes["move"] == "up"]
    out["down"] = changes[changes["move"] == "down"]
    out["flag_line"] = THR
    return out


@st.cache_data(show_spinner=False)
def demo_flip():
    """A customer who is likely to stay now and likely to leave after ONE simple edit (Contract to Month-to-month).

    Found by searching the loaded model, so the walkthrough always matches the model that is running.
    Returns (record, column, from_value, to_value).
    """
    from core import PRESETS, score_rows

    base = dict(PRESETS["Fresh fiber line"])
    cands = []
    for tenure in (4, 8, 12, 18, 24, 30, 40):
        for net in ("DSL", "Fiber optic"):
            for support in ("Yes", "No"):
                for pay in ("Bank transfer (automatic)", "Credit card (automatic)", "Mailed check"):
                    for bill in (45.0, 60.0, 75.0, 90.0):
                        r = dict(base, tenure=tenure, InternetService=net, TechSupport=support, OnlineSecurity=support,
                                 PaymentMethod=pay, MonthlyCharges=bill, Contract="One year", PaperlessBilling="No",
                                 StreamingTV="No", StreamingMovies="No", TotalCharges=round(tenure * bill, 2))
                        cands.append(r)
    df = pd.DataFrame(cands)
    before = score_rows(df)
    after = score_rows(df.assign(Contract="Month-to-month"))
    ok = (before >= THR - 0.25) & (before < THR - 0.05) & (after >= THR + 0.10)
    if not ok.any():
        return None
    i = int(np.argmax(np.where(ok, after - before, -1)))
    return cands[i], "Contract", "One year", "Month-to-month"
