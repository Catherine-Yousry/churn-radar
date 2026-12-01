"""Live monitor: customers arrive one by one and the model scores each one as it arrives.

Two sources:
- Your file (Excel or CSV): the real outcome is unknown, so the monitor only shows what the model predicts.
  If the file happens to have a Churn column, the outcomes are known and the monitor also checks the model against them.
- The test customers the model never saw: outcomes are known, so it shows how often the model was right.
"""
import hashlib
import io
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from changes import LEAVE, STAY, read_table, sample_frame
from core import ALARM, BTN_KW, CHART_KW, DF_KW, FEATS, M, NEUTRAL, TEAL, THR, esc, get_test, run_fragment, style
from ui_batch import prepare, score_file

SPEEDS = {"Calm": 2.0, "Normal": 1.0, "Fast": 0.4}
SOURCES = ["Your file", "Test customers with known outcomes"]
OUTCOMES = {
    "Caught": "The customer left and the model flagged them.",
    "Missed": "The customer left and the model did not flag them.",
    "False alarm": "The customer stayed but the model flagged them.",
    "Correct": "The customer stayed and the model did not flag them.",
}


# ----------------------------------------------------------------------------
# Loading a source and stepping through it
# ----------------------------------------------------------------------------
def _clear_stream():
    s = st.session_state
    s["live_i"], s["live_log"], s["live_ts"] = 0, [], 0.0
    s["live_on"] = False  # starting over also stops the stream


def _load(frame: pd.DataFrame, labeled: bool, sig, name: str, kind: str):
    s = st.session_state
    frame = frame.reset_index(drop=True).copy()
    frame["_id"] = frame["customerID"].astype(str) if "customerID" in frame else (np.arange(len(frame)) + 1).astype(str)
    s["live_frame"], s["live_labeled"], s["live_sig"], s["live_name"], s["live_kind"] = frame, labeled, sig, name, kind
    s["live_order"] = np.random.default_rng(7).permutation(len(frame)) if kind == "test" else np.arange(len(frame))
    _clear_stream()


def _advance(n: int = 1):
    """Score the next n customers in one batch, as they arrive, and add them to the log."""
    s = st.session_state
    i = s["live_i"]
    idx = s["live_order"][i:i + n]
    if len(idx) == 0:
        return
    chunk = s["live_frame"].iloc[idx].reset_index(drop=True)
    scored = score_file(chunk)
    for k in range(len(chunk)):
        r = scored.iloc[k]
        entry = dict(
            id=r["_id"], contract=r["Contract"], internet=r["InternetService"], months=int(r["tenure"]),
            bill=float(r["MonthlyCharges"]), score=float(r["score"]), flag=bool(r["flagged"]),
            driver=r["main_driver"], left=None, outcome=None)
        if s["live_labeled"]:
            left = str(chunk.loc[k, "Churn"]).strip().capitalize() == "Yes"
            entry["left"] = left
            entry["outcome"] = ("Caught" if entry["flag"] else "Missed") if left else ("False alarm" if entry["flag"] else "Correct")
        s["live_log"].append(entry)
    s["live_i"] = i + len(idx)


# ----------------------------------------------------------------------------
# What is shown
# ----------------------------------------------------------------------------
def _card(e: dict, labeled: bool) -> str:
    colour = ALARM if e["flag"] else TEAL
    parts = [
        '<div style="border:1px solid rgba(128,128,128,.35);border-radius:14px;padding:16px 18px">',
        f'<div style="font-size:13px;opacity:.7">Customer {esc(e["id"])} just arrived</div>',
        f'<div style="font-size:32px;font-weight:800;color:{colour};line-height:1.1;margin:6px 0">'
        f'{LEAVE if e["flag"] else STAY}</div>',
        '<div style="position:relative;height:12px;border-radius:6px;background:rgba(128,128,128,.25);margin:16px 0 8px">',
        f'<div style="width:{e["score"] * 100:.0f}%;height:100%;border-radius:6px;background:{colour}"></div>',
        f'<div style="position:absolute;left:{THR * 100:.0f}%;top:-4px;width:2px;height:20px;background:currentColor;opacity:.7"></div>',
        '</div>',
        f'<div style="font-size:14px">Score {e["score"]:.2f}, flag line {THR:.2f}</div>',
        f'<div style="font-size:14px;opacity:.8;margin-top:8px">{esc(e["contract"])}, {esc(e["internet"])}, '
        f'{e["months"]} months, {esc("$" + format(e["bill"], ".2f"))} a month</div>',
    ]
    if e["flag"]:
        parts.append(f'<div style="margin-top:10px;font-size:14px"><b>Main reason:</b> {esc(e["driver"])}</div>')
    if labeled:
        parts.append(f'<div style="margin-top:12px;font-size:15px"><b>{e["outcome"]}.</b> {OUTCOMES[e["outcome"]]}</div>')
    parts.append("</div>")
    return "".join(parts)


def _show():
    s = st.session_state
    labeled, log, total = s["live_labeled"], s["live_log"], len(s["live_frame"])
    df, n = pd.DataFrame(log), len(log)
    flagged = int(df["flag"].sum()) if n else 0

    if labeled:
        counts = df["outcome"].value_counts() if n else pd.Series(dtype=int)
        caught, missed, false_alarm = (int(counts.get(k, 0)) for k in ("Caught", "Missed", "False alarm"))
        recall = caught / (caught + missed) if caught + missed else float("nan")
        precision = caught / flagged if flagged else float("nan")
        m = st.columns(6)
        m[0].metric("Customers seen", f"{n:,} / {total:,}")
        m[1].metric("Flagged", f"{flagged:,}")
        m[2].metric("Leavers caught", f"{caught:,}")
        m[3].metric("Leavers missed", f"{missed:,}")
        m[4].metric("False alarms", f"{false_alarm:,}")
        m[5].metric("Running recall", "n/a" if np.isnan(recall) else f"{recall:.2f}",
                    help="Share of leavers caught so far.")
    else:
        at_risk = float(df.loc[df["flag"], "bill"].sum()) if n else 0.0
        m = st.columns(5)
        m[0].metric("Customers seen", f"{n:,} / {total:,}")
        m[1].metric(LEAVE, f"{flagged:,}")
        m[2].metric(STAY, f"{n - flagged:,}")
        m[3].metric("Share likely to leave", f"{flagged / n:.0%}" if n else "n/a")
        m[4].metric("Monthly bill at risk", f"${at_risk:,.0f}", help="Sum of the monthly bills of the customers likely to leave.")

    if not n:
        st.info("Press the toggle to start the stream, or use Next customer to step through one at a time.")
        return

    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown(_card(log[-1], labeled), unsafe_allow_html=True)
    with right:
        recent = df.tail(10).iloc[::-1]
        table = pd.DataFrame({
            "Customer": recent["id"], "Contract": recent["contract"], "Months": recent["months"],
            "Bill ($)": recent["bill"], "Score": recent["score"],
            "State": recent["flag"].map({True: LEAVE, False: STAY}), "Main reason": recent["driver"]})
        if labeled:
            table["Actually left"] = recent["left"].map({True: "Yes", False: "No"})
            table["Result"] = recent["outcome"]
        st.dataframe(
            table, hide_index=True, height=390,
            column_config={
                "Score": st.column_config.ProgressColumn("Score", min_value=0.0, max_value=1.0, format="%.2f"),
                "Bill ($)": st.column_config.NumberColumn(format="%.2f")},
            **DF_KW)

    if n >= 15:
        x = np.arange(1, n + 1)
        fig = go.Figure()
        if labeled:
            cum_left, cum_caught, cum_flag = df["left"].cumsum(), (df["outcome"] == "Caught").cumsum(), df["flag"].cumsum()
            fig.add_trace(go.Scatter(x=x, y=(cum_caught / cum_left.replace(0, np.nan)), name="Recall so far",
                                     line=dict(color=TEAL, width=3)))
            fig.add_trace(go.Scatter(x=x, y=(cum_caught / cum_flag.replace(0, np.nan)), name="Precision so far",
                                     line=dict(color=ALARM, width=3)))
            if s["live_kind"] == "test":
                tm = M["meta"]["test_metrics"]
                fig.add_hline(y=tm["Recall"], line_dash="dot", line_color=NEUTRAL)
                fig.add_hline(y=tm["Precision"], line_dash="dot", line_color=NEUTRAL)
            note = ("Recall and precision so far, checked against what really happened. "
                    + ("Dotted lines are the notebook's final test numbers. " if s["live_kind"] == "test" else "")
                    + "Early on the curves wobble, then settle.")
        else:
            fig.add_trace(go.Scatter(x=x, y=df["flag"].cumsum() / x, name=f"Share {LEAVE.lower()}", line=dict(color=ALARM, width=3)))
            note = f"Share of the customers seen so far that the model marks as {LEAVE.lower()}. It settles as more arrive."
        style(fig, height=280, margin=dict(l=0, r=10, t=10, b=0),
              xaxis=dict(title="Customers seen", showgrid=False),
              yaxis=dict(range=[0, 1.02], tickformat=".0%" if not labeled else None, title=None),
              legend=dict(orientation="h", y=1.15, x=0))
        st.plotly_chart(fig, key="live_chart_1", config={"displayModeBar": False}, **CHART_KW)
        st.caption(note)

    if n >= total:
        if labeled:
            tail = ("They are the same numbers the notebook reports for its test set." if s["live_kind"] == "test" else "")
            st.success(f"All {total:,} customers processed. Recall {recall:.3f} and precision {precision:.3f}. {tail}".strip())
        else:
            st.success(f"All {total:,} customers scored: {flagged:,} {LEAVE.lower()} ({flagged / total:.0%}). "
                       "These are predictions. This file has no real outcomes, so nothing here says whether they turn out right.")


def _body():
    s = st.session_state
    secs = SPEEDS[s["live_speed"]]
    if s.get("live_on") and s["live_i"] < len(s["live_frame"]) and time.time() - s["live_ts"] >= 0.8 * secs:
        _advance(1)
        s["live_ts"] = time.time()
    _show()


# ----------------------------------------------------------------------------
# Screen
# ----------------------------------------------------------------------------
def _resolve_source():
    """Pick the source, load it into the stream when it changed, and say whether there is anything to stream."""
    s = st.session_state
    src = st.radio("Where do the customers come from?", SOURCES, horizontal=True, key="live_src")
    if src == SOURCES[1]:
        te = get_test()
        if te is None:
            st.info("The known-outcome customers need Telco_Customer_Churn_Preprocessed.csv next to app.py.")
            return False
        sig = ("test",)
        if s.get("live_sig") != sig:
            frame = te[["customerID"] + FEATS].copy()
            frame["Churn"] = te["churned"].map({0: "No", 1: "Yes"})
            _load(frame, True, sig, "the unseen test customers", "test")
        return True

    a, b = st.columns([3, 2], gap="large")
    up = a.file_uploader("Customer file (.xlsx or .csv), the same columns as Batch scoring", type=["xlsx", "csv"], key="live_file")
    sample = b.toggle("Use the sample file", key="live_sample", help="Nine example customers, so you can try the monitor without a file.")
    if up is not None:
        try:
            raw = read_table(io.BytesIO(up.getvalue()), up.name)
        except Exception as exc:
            st.error(f"Could not read that file: {exc}")
            return False
        sig, name = ("file", up.name, hashlib.md5(up.getvalue()).hexdigest()), up.name
    elif sample:
        raw, sig, name = sample_frame(), ("sample",), "the sample file"
    else:
        st.info("Upload an Excel or CSV file, or switch on the sample file. The monitor then scores its customers one by one. "
                "Because the file is new, it only shows what the model predicts, not what really happens.")
        return False

    df, notes = prepare(raw)
    for level, msg in notes:
        getattr(st, level)(msg)
    if df is None:
        return False
    labeled = "Churn" in df.columns and df["Churn"].astype(str).str.strip().str.capitalize().isin(["Yes", "No"]).all()
    if s.get("live_sig") != sig:
        _load(df, bool(labeled), sig, name, "file")
    if labeled:
        st.caption("This file has a Churn column, so the real outcomes are known and the monitor checks the model against them.")
    else:
        st.caption("This file has no outcomes, so the monitor shows predictions only.")
    return True


def render():
    s = st.session_state
    st.markdown("#### Customers arriving live")
    st.caption("Each customer is scored the moment it arrives. Likely to leave means a score at or above the flag line, "
               "which is a risk, not a certainty.")
    if not _resolve_source():
        return

    c1, c2, c3, c4 = st.columns([2, 3, 2, 2])
    on = c1.toggle("Stream customers", key="live_on")
    c2.select_slider("Speed", options=list(SPEEDS), value="Normal", key="live_speed")
    c3.button("Next customer", on_click=_advance, args=(1,), **BTN_KW)
    c3.button("Skip ahead 100", on_click=_advance, args=(100,), **BTN_KW)
    c4.button("Start over", on_click=_clear_stream, **BTN_KW)

    done = s["live_i"] >= len(s["live_frame"])
    every = SPEEDS[s["live_speed"]] if on and not done else None
    run_fragment(_body, run_every=every)
