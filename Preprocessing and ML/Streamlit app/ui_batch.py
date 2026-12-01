"""Batch scoring: score a customer file, see who moves when the file changes, or watch a file live."""
import hashlib
import io
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from changes import LEAVE, STAY, demo_flip, diff_scored, read_table, sample_frame, to_excel_bytes
from core import (
    ALARM, CATS, CHART_KW, DF_KW, DL_KW, FEATS, FRIENDLY, HERE, PRESETS, TEAL, THR, get_test, metrics_at,
    run_fragment, score_rows, shap_table, shown, style,
)

MAX_ROWS = 20000
NUMERIC = ["SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"]
DEFAULT_WATCH = HERE / "customers_watch.xlsx"
WATCH_EVERY = 2.0


# ----------------------------------------------------------------------------
# Reading, checking and scoring a file
# ----------------------------------------------------------------------------
def template_df() -> pd.DataFrame:
    rows = []
    for i, (_, r) in enumerate(PRESETS.items(), start=1):
        r = dict(r)
        r["TotalCharges"] = round(r["tenure"] * r["MonthlyCharges"], 2)
        rows.append({"customerID": f"EXAMPLE-{i}", **r})
    return pd.DataFrame(rows)[["customerID"] + FEATS]


def prepare(df: pd.DataFrame):
    """Check the file against what the model expects. Returns (clean frame or None, notes)."""
    notes = []
    missing = [f for f in FEATS if f not in df.columns]
    if missing:
        return None, [("error", "These columns are missing: " + ", ".join(missing))]
    if len(df) == 0:
        return None, [("error", "The file has no rows.")]
    if len(df) > MAX_ROWS:
        df = df.head(MAX_ROWS)
        notes.append(("warning", f"Only the first {MAX_ROWS:,} rows are scored."))
    df = df.copy().reset_index(drop=True)
    for c in CATS:
        canon = {v.lower(): v for v in CATS[c]}
        df[c] = df[c].astype(str).str.strip().map(lambda x, canon=canon: canon.get(x.lower(), x))
        unknown = sorted(set(df[c]) - set(CATS[c]))
        if unknown:
            notes.append(("warning", f"{FRIENDLY.get(c, c)} has values the model has not seen: {', '.join(unknown[:5])}. "
                                     "The model ignores them for that field."))
    df["SeniorCitizen"] = df["SeniorCitizen"].replace({"Yes": 1, "No": 0, "yes": 1, "no": 0})
    gaps = []
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c].astype(str).str.strip(), errors="coerce")
        if df[c].isna().any():
            gaps.append(f"{FRIENDLY.get(c, c)} ({int(df[c].isna().sum())})")
    if gaps:
        notes.append(("info", "Empty or non-numeric values, filled with the training median: " + ", ".join(gaps) + "."))
    return df, notes


@st.cache_data(show_spinner="Scoring customers")
def score_file(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["score"] = score_rows(df)
    out["flagged"] = out["score"] >= THR
    S, _ = shap_table(df)
    vals, cols = S.to_numpy(), list(S.columns)
    top = vals.argmax(axis=1)
    raw = df[FEATS].to_dict("records")
    out["main_driver"] = [
        f"{FRIENDLY.get(cols[j], cols[j])}: {shown(raw[i], cols[j])}" if vals[i, j] > 0 else "Nothing pushes the score up"
        for i, j in enumerate(top)]
    return out


# ----------------------------------------------------------------------------
# Showing what changed
# ----------------------------------------------------------------------------
def _plural(n: int, word: str = "customer") -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def render_diff(d: dict | None, heading: str):
    if d is None:
        return
    st.markdown(f"##### {heading}")
    if d.get("mismatch"):
        st.info("The two versions share too few customers to compare them.")
        return
    up, down, ch = d["up"], d["down"], d["changes"]
    if len(up):
        st.error(f"Warning: {_plural(len(up))} moved from {STAY.lower()} to {LEAVE.lower()}.")
    if len(down):
        st.success(f"{_plural(len(down))} moved from {LEAVE.lower()} to {STAY.lower()}.")
    if not len(ch):
        st.info("No customer changed. The file has the same customers with the same values.")
    elif not len(up) and not len(down):
        st.info(f"{_plural(len(ch))} edited, but none crossed the flag line of {THR:.2f}.")
    if d["added"] or d["removed"]:
        st.caption(f"{d['added']} customers added and {d['removed']} removed since the last version.")
    if len(ch):
        order = {"up": 0, "down": 1, "same": 2}
        show = ch.assign(_o=ch["move"].map(order)).sort_values(["_o", "delta"], ascending=[True, False])
        st.dataframe(show[["Customer", "Before", "After", "What changed in the file"]], hide_index=True,
                     height=min(420, 40 + 35 * len(show)), **DF_KW)


def _summary_metrics(scored: pd.DataFrame, source: str):
    n, nf = len(scored), int(scored["flagged"].sum())
    st.markdown(f"##### {n:,} customers from {source}")
    m = st.columns(4)
    m[0].metric("Customers", f"{n:,}")
    m[1].metric("Likely to leave", f"{nf:,}", help=f"{nf / n:.0%} of the file scored at or above {THR:.2f}.")
    m[2].metric("Monthly bill at risk", f"${scored.loc[scored['flagged'], 'MonthlyCharges'].sum():,.0f}",
                help="Sum of the monthly bills of the customers likely to leave.")
    m[3].metric("Average score", f"{scored['score'].mean():.2f}")


# ----------------------------------------------------------------------------
# Tab: score a file
# ----------------------------------------------------------------------------
def _score_body():
    s, te = st.session_state, get_test()
    st.caption("Upload an Excel or CSV file with the columns the model was trained on. Every customer gets a score, a "
               "state and the main reason. Upload a new version after editing and the app tells you who changed state.")
    a, b = st.columns([3, 2], gap="large")
    up = a.file_uploader("Customer file (.xlsx or .csv)", type=["xlsx", "csv"], key="batch_file")
    with b:
        st.download_button("Download an Excel template", to_excel_bytes(template_df()), "customers_template.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_tpl_xlsx", **DL_KW)
        st.download_button("Download a CSV template", template_df().to_csv(index=False).encode("utf-8"),
                           "customers_template.csv", "text/csv", key="dl_tpl_csv", **DL_KW)
        demo = st.toggle("Use the unseen test customers as a demo file", key="batch_demo", disabled=te is None,
                         help="Needs the project CSV next to app.py." if te is None else None)

    if up is not None:
        try:
            raw = read_table(io.BytesIO(up.getvalue()), up.name)
        except Exception as exc:  # unreadable file
            st.error(f"Could not read that file: {exc}")
            return
        source, sig = up.name, (up.name, hashlib.md5(up.getvalue()).hexdigest())
    elif demo and te is not None:
        raw = te[["customerID"] + FEATS].copy()
        raw["Churn"] = te["churned"].map({0: "No", 1: "Yes"})
        source, sig = "the unseen test customers", ("demo",)
    else:
        st.info("Upload a file, or switch on the demo to see how it works.")
        return

    df, notes = prepare(raw)
    for level, msg in notes:
        getattr(st, level)(msg)
    if df is None:
        return
    scored = score_file(df)

    # A new version of the file arrived: compare it with the one before
    if s.get("batch_sig") != sig:
        before = s.get("batch_cur")
        s["batch_diff"] = diff_scored(before, scored) if before is not None else None
        s["batch_before_name"] = s.get("batch_cur_name")
        s["batch_cur"], s["batch_cur_name"], s["batch_sig"] = scored, source, sig
    if s.get("batch_diff") is not None:
        render_diff(s["batch_diff"], f"What changed since {s.get('batch_before_name')}")
        st.button("Forget the earlier version", key="batch_forget", on_click=lambda: s.update(
            batch_diff=None, batch_cur=None, batch_sig=None))
    else:
        st.caption("This is the first version in this session. Upload an edited copy to see who changes state.")

    _summary_metrics(scored, source)
    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure(go.Histogram(x=scored["score"], xbins=dict(start=0, end=1, size=0.025), marker_color=TEAL))
        fig.add_vline(x=THR, line_dash="dash", line_color=ALARM, annotation_text="flag line", annotation_position="top")
        style(fig, height=300, margin=dict(l=0, r=10, t=20, b=0), xaxis=dict(title="Score", showgrid=False, range=[0, 1]),
              yaxis=dict(title="Customers", showgrid=False))
        st.plotly_chart(fig, key="batch_chart_1", config={"displayModeBar": False}, **CHART_KW)
    with c2:
        by = scored.groupby("Contract")["flagged"].agg(["mean", "sum", "size"]).reindex(CATS["Contract"]).dropna()
        fig = go.Figure(go.Bar(x=by.index, y=by["mean"], marker_color=ALARM,
                               text=[f"{r:.0%}<br>{int(n)} of {int(z)}" for r, n, z in zip(by["mean"], by["sum"], by["size"])],
                               textposition="outside", cliponaxis=False))
        style(fig, height=300, margin=dict(l=0, r=0, t=20, b=0),
              yaxis=dict(title="Share likely to leave", tickformat=".0%", showgrid=False,
                         range=[0, min(1.1, max(0.1, by["mean"].max() * 1.35))]))
        st.plotly_chart(fig, key="batch_chart_2", config={"displayModeBar": False}, **CHART_KW)

    if "Churn" in scored.columns and scored["Churn"].isin(["Yes", "No"]).all():
        mt = metrics_at(scored["Churn"].map({"No": 0, "Yes": 1}), scored["score"], THR)
        st.markdown(f"This file has a Churn column, so the model can be checked: recall **{mt['recall']:.3f}**, "
                    f"precision **{mt['precision']:.3f}** ({mt['tp']} leavers caught, {mt['fn']} missed, {mt['fp']} false alarms).")

    st.markdown("##### Who to call first")
    lo = st.slider("Show customers scoring at least", 0.0, 1.0, float(THR), 0.01, key="batch_min")
    st.dataframe(_ranked_table(scored, lo).head(500), hide_index=True, height=420,
                 column_config=_cols(), **DF_KW)
    n_shown = int((scored["score"] >= lo).sum())
    st.caption(f"{n_shown:,} customers shown" + (", first 500 in the table" if n_shown > 500 else "") +
               ". The download has every customer in the file.")
    export = scored.assign(state=scored["flagged"].map({True: LEAVE, False: STAY}),
                           flagged=scored["flagged"].map({True: "Yes", False: "No"})).sort_values("score", ascending=False)
    st.download_button("Download scored file (CSV)", export.to_csv(index=False).encode("utf-8"), "customers_scored.csv",
                       "text/csv", key="batch_download")


def _ranked_table(scored: pd.DataFrame, lo: float) -> pd.DataFrame:
    view = scored[scored["score"] >= lo].sort_values("score", ascending=False)
    ident = "customerID" if "customerID" in scored.columns else None
    return pd.DataFrame({
        "Customer": view[ident] if ident else view.index + 1,
        "Score": view["score"], "State": view["flagged"].map({True: LEAVE, False: STAY}),
        "Main reason": view["main_driver"], "Contract": view["Contract"], "Months": view["tenure"].astype(int),
        "Bill ($)": view["MonthlyCharges"]})


def _cols():
    return {"Score": st.column_config.ProgressColumn("Score", min_value=0.0, max_value=1.0, format="%.2f"),
            "Bill ($)": st.column_config.NumberColumn(format="%.2f")}


# ----------------------------------------------------------------------------
# Tab: watch a file live
# ----------------------------------------------------------------------------
def _reset_watch():
    s = st.session_state
    for k in ("watch_cur", "watch_mtime", "watch_when", "watch_error", "watch_notes"):
        s[k] = None
    s["watch_log"] = []


def _make_sample():
    sample_frame().to_excel(DEFAULT_WATCH, index=False, engine="openpyxl")
    st.session_state["watch_path"] = str(DEFAULT_WATCH)
    _reset_watch()


def _log_event(d: dict, name: str):
    s = st.session_state
    if not d.get("mismatch") and not len(d["changes"]):
        return  # saved again with nothing different: keep the last meaningful change on screen
    entry = {"time": datetime.now(), "name": name, "diff": d}
    s["watch_log"] = ([entry] + s.get("watch_log", []))[:15]
    if d.get("mismatch"):
        return
    n_up, n_down, n_ch = len(d["up"]), len(d["down"]), len(d["changes"])
    if n_up:
        who = ", ".join(d["up"]["Customer"].head(3))
        st.toast(f"{_plural(n_up)} moved to {LEAVE.lower()}: {who}", icon="⚠️")
    elif n_down:
        st.toast(f"{_plural(n_down)} moved to {STAY.lower()}", icon="✅")
    elif n_ch:
        st.toast(f"{_plural(n_ch)} edited, none crossed the flag line", icon="ℹ️")


def _watch_body():
    s = st.session_state
    path = Path(str(s.get("watch_path", "")).strip().strip('"'))
    if not s.get("watch_on"):
        st.info("Switch on Watch this file. Then edit and save the file in Excel and the warning shows up here by itself.")
        return
    if s.get("watch_seen_path") != str(path):
        _reset_watch()
        s["watch_seen_path"] = str(path)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        st.warning(f"File not found: {path}")
        return

    if mtime != s.get("watch_mtime"):
        try:
            df, notes = prepare(read_table(path, path.name))
            if df is None:
                raise ValueError(notes[0][1])
            scored = score_file(df)
        except Exception as exc:  # file still being saved, or not a valid customer file
            s["watch_error"] = f"Could not read the file yet: {exc}"
        else:
            before = s.get("watch_cur")
            if before is not None:
                _log_event(diff_scored(before, scored), path.name)
            s.update(watch_cur=scored, watch_mtime=mtime, watch_when=datetime.now(), watch_error=None, watch_notes=notes)

    if s.get("watch_error"):
        st.warning(s["watch_error"])
    cur = s.get("watch_cur")
    if cur is None:
        return
    for level, msg in s.get("watch_notes") or []:
        getattr(st, level)(msg)
    st.caption(f"Watching {path.name}. Last read at {s['watch_when']:%H:%M:%S}: {len(cur):,} customers, "
               f"{int(cur['flagged'].sum())} likely to leave.")

    log = s.get("watch_log", [])
    if log:
        last = log[0]
        render_diff(last["diff"], f"Latest change, saved at {last['time']:%H:%M:%S}")
        if len(log) > 1:
            with st.expander(f"Earlier changes ({len(log) - 1})"):
                for e in log[1:]:
                    d = e["diff"]
                    if d.get("mismatch"):
                        st.write(f"{e['time']:%H:%M:%S}: the file changed too much to compare.")
                    else:
                        st.write(f"{e['time']:%H:%M:%S}: {len(d['changes'])} edited, {len(d['up'])} moved to "
                                 f"{LEAVE.lower()}, {len(d['down'])} moved to {STAY.lower()}.")
    else:
        st.info("Baseline saved. Now change a customer in the file and save it.")

    st.markdown("##### Right now")
    st.dataframe(_ranked_table(cur, 0.0).head(12), hide_index=True, column_config=_cols(), **DF_KW)


def _watch_tab():
    s = st.session_state
    s.setdefault("watch_path", str(DEFAULT_WATCH))
    s.setdefault("watch_log", [])
    st.caption("Point the app at a customer file on this computer. Every time you save it, the app re-scores everyone and "
               "warns you when a customer changes state. This works when the app runs on your own computer.")
    a, b = st.columns([4, 2], gap="large")
    a.text_input("File to watch (.xlsx or .csv)", key="watch_path")
    with b:
        st.toggle("Watch this file", key="watch_on")
        st.button("Create a sample file here", key="watch_make", on_click=_make_sample,
                  help="Writes customers_watch.xlsx next to app.py with a few customers to play with.")
    demo = demo_flip()
    with st.expander("How to try it"):
        if demo is None:
            st.markdown("Press **Create a sample file here**, switch on **Watch this file**, then edit a customer in "
                        "`customers_watch.xlsx` and save.")
        else:
            _, col, was, now = demo
            st.markdown(
                "1. Press **Create a sample file here**, then switch on **Watch this file**.\n"
                "2. Open `customers_watch.xlsx` in Excel.\n"
                f"3. Find the customer `DEMO-FLIP`. Change **{FRIENDLY.get(col, col)}** from `{was}` to `{now}` and save the file.\n"
                "4. Within a couple of seconds a red warning shows that this customer moved to likely to leave, "
                "with the edit you made. Change it back and save to see the green message."
            )
    every = WATCH_EVERY if s.get("watch_on") else None
    run_fragment(_watch_body, run_every=every)


def render():
    t1, t2 = st.tabs(["Score a file", "Watch a file live"])
    with t1:
        run_fragment(_score_body)
    with t2:
        _watch_tab()
