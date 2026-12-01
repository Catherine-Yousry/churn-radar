"""Model lab: how good the model is, what the flag line trades off, and what it learned."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

from core import (
    ALARM, CHART_KW, FRIENDLY, INK, M, NEUTRAL, TEAL, THR, get_test, metrics_at, run_fragment, split_check, style,
    test_shap_table,
)

CFG = {"displayModeBar": False}


# ----------------------------------------------------------------------------
# Reusable figures
# ----------------------------------------------------------------------------
def confusion_fig(m: dict):
    z = [[m["tn"], m["fp"]], [m["fn"], m["tp"]]]
    totals = [m["tn"] + m["fp"], m["fn"] + m["tp"]]
    text = [[f"<b>{z[r][c]:,}</b><br>{z[r][c] / totals[r]:.0%} of row" if totals[r] else f"{z[r][c]:,}"
             for c in range(2)] for r in range(2)]
    fig = go.Figure(go.Heatmap(
        z=[[0, 1], [1, 0]], x=["Not flagged", "Flagged"], y=["Stayed", "Left"], text=text, texttemplate="%{text}",
        colorscale=[[0, "rgba(14,124,134,0.45)"], [1, "rgba(214,40,57,0.40)"]], showscale=False, hoverinfo="skip",
        xgap=4, ygap=4, textfont=dict(size=15)))
    style(fig, height=300, margin=dict(l=0, r=0, t=10, b=0), yaxis=dict(autorange="reversed", title="What happened"),
          xaxis=dict(title="What the model said", side="bottom"))
    return fig


def _marker(x, y, name):
    return go.Scatter(x=[x], y=[y], mode="markers", name=name, hoverinfo="skip",
                      marker=dict(symbol="star", size=18, color=INK, line=dict(color="white", width=2)))


def roc_fig(y, p, m):
    fpr, tpr, _ = roc_curve(y, p)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fpr, y=tpr, name="Model", line=dict(color=TEAL, width=3)))
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], name="Coin flip", line=dict(color=NEUTRAL, dash="dash")))
    fig.add_trace(_marker(m["fp"] / max(1, m["fp"] + m["tn"]), m["recall"], "Flag line"))
    style(fig, height=320, margin=dict(l=0, r=10, t=10, b=0), legend=dict(orientation="h", y=1.14, x=0),
          xaxis=dict(title="Stayers flagged by mistake", showgrid=False, range=[0, 1]),
          yaxis=dict(title="Leavers caught", showgrid=False, range=[0, 1.02]))
    return fig


def pr_fig(y, p, m):
    prec, rec, _ = precision_recall_curve(y, p)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=rec, y=prec, name="Model", line=dict(color=TEAL, width=3)))
    fig.add_hline(y=float(np.mean(y)), line_dash="dash", line_color=NEUTRAL)
    fig.add_trace(_marker(m["recall"], m["precision"], "Flag line"))
    style(fig, height=320, margin=dict(l=0, r=10, t=10, b=0), legend=dict(orientation="h", y=1.14, x=0),
          xaxis=dict(title="Leavers caught (recall)", showgrid=False, range=[0, 1]),
          yaxis=dict(title="Flagged who really left (precision)", showgrid=False, range=[0, 1.02]))
    return fig


def score_hist_fig(te, t=THR):
    fig = go.Figure()
    for flag, name, colour in ((0, "Stayed", TEAL), (1, "Left", ALARM)):
        fig.add_trace(go.Histogram(x=te.loc[te["churned"] == flag, "score"], name=name, nbinsx=40,
                                   marker_color=colour, opacity=0.6, xbins=dict(start=0, end=1, size=0.025)))
    fig.add_vline(x=t, line_dash="dash", line_color=INK, annotation_text="flag line", annotation_position="top")
    style(fig, height=300, margin=dict(l=0, r=10, t=20, b=0), barmode="overlay",
          xaxis=dict(title="Model score", showgrid=False, range=[0, 1]), yaxis=dict(title="Customers", showgrid=False),
          legend=dict(orientation="h", y=1.14, x=0))
    return fig


def gains_fig(y, p, m):
    order = np.argsort(-np.asarray(p))
    caught = np.cumsum(np.asarray(y)[order]) / max(1, int(np.sum(y)))
    x = np.arange(1, len(y) + 1) / len(y)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=caught, name="Contact riskiest first", line=dict(color=TEAL, width=3)))
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], name="Contact at random", line=dict(color=NEUTRAL, dash="dash")))
    fig.add_trace(_marker(m["flagged_share"], m["recall"], "Chosen flag line"))
    style(fig, height=320, margin=dict(l=0, r=10, t=10, b=0), legend=dict(orientation="h", y=1.14, x=0),
          xaxis=dict(title="Share of customers contacted", showgrid=False, tickformat=".0%", range=[0, 1]),
          yaxis=dict(title="Share of leavers reached", showgrid=False, tickformat=".0%", range=[0, 1.02]))
    return fig


# ----------------------------------------------------------------------------
# Tab 1: performance
# ----------------------------------------------------------------------------
def _performance(te):
    y, p = te["churned"].to_numpy(), te["score"].to_numpy()
    m = metrics_at(y, p, THR)
    roc_auc, pr_auc = roc_auc_score(y, p), average_precision_score(y, p)
    nb = M["meta"]["test_metrics"]
    stay_share = 1 - float(np.mean(y))

    st.markdown(f"On the **{len(te):,} customers the model never trained on**, at the flag line of **{THR:.2f}**:")
    r1 = st.columns(3)
    r1[0].metric("Recall", f"{m['recall']:.3f}", help="Of every 100 customers who really left, how many the model flagged.")
    r1[1].metric("Precision", f"{m['precision']:.3f}", help="Of every 100 customers the model flagged, how many really left.")
    r1[2].metric("F1", f"{m['f1']:.3f}", help="One number that balances recall and precision.")
    r2 = st.columns(3)
    r2[0].metric("Accuracy", f"{m['accuracy']:.3f}",
                 help=f"Share of all customers classified correctly. Flagging nobody would already score {stay_share:.0%}, "
                      "which is why recall leads here.")
    r2[1].metric("ROC-AUC", f"{roc_auc:.3f}", help="How well scores separate leavers from stayers. 0.5 is a coin flip, 1.0 is perfect.")
    r2[2].metric("PR-AUC", f"{pr_auc:.3f}", help="Like ROC-AUC but stricter when leavers are the minority.")

    ours = [m["accuracy"], m["precision"], m["recall"], m["f1"], roc_auc, pr_auc]
    theirs = [nb["Accuracy"], nb["Precision"], nb["Recall"], nb["F1"], nb["ROC-AUC"], nb["PR-AUC"]]
    if max(abs(a - b) for a, b in zip(ours, theirs)) < 1e-3:
        st.caption("These six numbers match the notebook's test results.")
    else:
        st.warning("These numbers differ from the notebook's, so the CSV in this folder is not the data used for training.")

    st.markdown("##### What the flags look like in people")
    a, b = st.columns([1, 1], gap="large")
    with a:
        st.plotly_chart(confusion_fig(m), key="lab_chart_1", config=CFG, **CHART_KW)
    with b:
        left_total = m["tp"] + m["fn"]
        st.markdown(
            f"- **{m['tp']}** of the **{left_total}** customers who left were flagged. **{m['fn']}** slipped through.\n"
            f"- **{m['fp']}** customers who stayed were flagged too. Those are the false alarms, and each would get "
            f"a retention offer they did not need.\n"
            f"- The model flags **{m['flagged_share']:.0%}** of all customers to reach **{m['recall']:.0%}** of the leavers."
        )

    st.markdown("##### How well it separates leavers from stayers")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.caption("ROC curve. The star is the flag line. Higher and further left is better.")
        st.plotly_chart(roc_fig(y, p, m), key="lab_chart_roc", config=CFG, **CHART_KW)
    with c2:
        st.caption("Precision against recall. The dashed line is what random flagging would give.")
        st.plotly_chart(pr_fig(y, p, m), key="lab_chart_pr", config=CFG, **CHART_KW)

    st.markdown("##### Where the scores land")
    st.plotly_chart(score_hist_fig(te), key="lab_chart_2", config=CFG, **CHART_KW)
    st.caption("Leavers pile up on the right and stayers on the left. The overlap in the middle is where the model "
               "cannot tell them apart, and it is why precision stays near one half.")


# ----------------------------------------------------------------------------
# Tab 2: the flag line and what it is worth
# ----------------------------------------------------------------------------
def _threshold_value(te):
    y, p = te["churned"].to_numpy(), te["score"].to_numpy()
    avg_bill = float(te["MonthlyCharges"].mean())

    st.markdown("Slide the flag line and watch who gets flagged. The notebook chose "
                f"**{THR:.2f}** to keep recall above 80%.")
    t = st.slider("Flag line", 0.05, 0.95, THR, 0.01, key="lab_thr")
    m = metrics_at(y, p, t)
    mm = st.columns(4)
    mm[0].metric("Recall", f"{m['recall']:.3f}")
    mm[1].metric("Precision", f"{m['precision']:.3f}")
    mm[2].metric("Customers flagged", f"{m['tp'] + m['fp']:,}", help=f"{m['flagged_share']:.0%} of the unseen customers.")
    mm[3].metric("Leavers missed", f"{m['fn']:,}")
    a, b = st.columns([1, 1], gap="large")
    with a:
        st.plotly_chart(confusion_fig(m), key="lab_chart_3", config=CFG, **CHART_KW)
    with b:
        st.plotly_chart(gains_fig(y, p, m), key="lab_chart_gains", config=CFG, **CHART_KW)
        st.caption("If a team could only call the riskiest customers first, this is how fast it reaches the leavers.")

    st.markdown("##### What is a flag worth?")
    st.caption("These three numbers are assumptions you can change, not data from the project.")
    v1, v2, v3 = st.columns(3)
    value = v1.number_input("Value of keeping a customer ($)", 0, 10000, int(round(avg_bill * 12, -1)), 50,
                            key="lab_value", help="Default is twelve months of the average monthly bill in this data.")
    offer = v2.number_input("Cost of one retention offer ($)", 0, 2000, int(round(avg_bill, -1)), 5, key="lab_offer",
                            help="Default is one month of the average bill, like a free month.")
    success = v3.slider("Offers that work (%)", 5, 90, 30, 5, key="lab_success") / 100

    grid = np.round(np.arange(0.05, 0.951, 0.01), 2)
    net = []
    for g in grid:
        mg = metrics_at(y, p, g)
        net.append(success * value * mg["tp"] - offer * (mg["tp"] + mg["fp"]))
    net = np.array(net)
    best = int(np.argmax(net))
    here = success * value * m["tp"] - offer * (m["tp"] + m["fp"])

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=grid, y=net, name="Net value", line=dict(color=TEAL, width=3)))
    fig.add_trace(go.Scatter(x=[t], y=[here], mode="markers", name="Your flag line", hoverinfo="skip",
                             marker=dict(symbol="star", size=18, color=INK, line=dict(color="white", width=2))))
    fig.add_trace(go.Scatter(x=[grid[best]], y=[net[best]], mode="markers", name="Best for these inputs", hoverinfo="skip",
                             marker=dict(size=13, color=ALARM, line=dict(color="white", width=2))))
    fig.add_vline(x=THR, line_dash="dot", line_color=NEUTRAL, annotation_text="notebook", annotation_position="top")
    style(fig, height=320, margin=dict(l=0, r=10, t=20, b=0), legend=dict(orientation="h", y=1.14, x=0),
          xaxis=dict(title="Flag line", showgrid=False), yaxis=dict(title="Net value on these customers ($)", showgrid=False))
    st.plotly_chart(fig, key="lab_chart_4", config=CFG, **CHART_KW)
    st.markdown(
        f"At **{t:.2f}** the net value is **${here:,.0f}**. With these inputs the best flag line is "
        f"**{grid[best]:.2f}** (${net[best]:,.0f}). The notebook sits at {THR:.2f} because the project put recall first."
    )
    st.caption("Net value = offers that work x value of a kept customer x leavers reached, minus the cost of every offer sent.")


# ----------------------------------------------------------------------------
# Tab 3: what the model learned
# ----------------------------------------------------------------------------
def _numeric_groups(col: pd.Series):
    edges = np.unique(np.quantile(col.dropna(), np.linspace(0, 1, 7)))
    labels = [f"{a:.0f} to {b:.0f}" for a, b in zip(edges[:-1], edges[1:])]
    return pd.cut(col, bins=edges, labels=labels, include_lowest=True), labels


def _learned(te):
    S, _ = test_shap_table()
    imp = S.abs().mean().sort_values(ascending=False)
    top = imp.head(10)
    st.markdown("##### What moves the score most, across all unseen customers")
    fig = go.Figure(go.Bar(x=top.values, y=[FRIENDLY.get(f, f) for f in top.index], orientation="h",
                           marker_color=TEAL, text=[f"{v:.2f}" for v in top.values], textposition="outside",
                           cliponaxis=False))
    style(fig, height=360, yaxis=dict(autorange="reversed"),
          xaxis=dict(title="Average size of the push (SHAP, log-odds)", showgrid=False))
    st.plotly_chart(fig, key="lab_chart_5", config=CFG, **CHART_KW)
    st.caption("The notebook ran an independent check, permutation importance on a separate holdout, and also "
               "ranked contract type first and tenure second.")

    st.markdown("##### Does the model agree with the data?")
    feats = list(imp.index)
    feat = st.selectbox("Pick a feature", feats, format_func=lambda f: FRIENDLY.get(f, f), key="lab_feature")
    col = te[feat]
    if feat in M["num_cols"] and feat != "SeniorCitizen":
        groups, order = _numeric_groups(col)
    else:
        groups = col.map({0: "No", 1: "Yes"}) if feat == "SeniorCitizen" else col
        order = None
    g = (pd.DataFrame({"group": groups, "push": S[feat], "left": te["churned"]})
         .groupby("group", observed=True).agg(n=("left", "size"), rate=("left", "mean"), push=("push", "mean")))
    g = g.reindex(order).dropna() if order else g.sort_values("rate", ascending=False)

    a, b = st.columns(2, gap="large")
    with a:
        st.caption("How often customers in each group actually left")
        fa = go.Figure(go.Bar(x=g.index.astype(str), y=g["rate"], marker_color=NEUTRAL,
                              text=[f"{r:.0%}<br>n={n}" for r, n in zip(g["rate"], g["n"])], textposition="outside",
                              cliponaxis=False))
        style(fa, height=330, margin=dict(l=0, r=0, t=30, b=0), yaxis=dict(tickformat=".0%", showgrid=False, range=[0, max(0.1, g["rate"].max() * 1.3)]))
        st.plotly_chart(fa, key="lab_chart_6", config=CFG, **CHART_KW)
    with b:
        st.caption("How hard the model pushes the score for that group, on average")
        fb = go.Figure(go.Bar(x=g.index.astype(str), y=g["push"],
                              marker_color=[ALARM if v > 0 else TEAL for v in g["push"]],
                              text=[f"{v:+.2f}" for v in g["push"]], textposition="outside", cliponaxis=False))
        style(fb, height=330, margin=dict(l=0, r=0, t=30, b=0), yaxis=dict(showgrid=False, zeroline=True, zerolinecolor=NEUTRAL))
        st.plotly_chart(fb, key="lab_chart_7", config=CFG, **CHART_KW)
    hi = g["rate"].idxmax()
    st.markdown(
        f"The highest churn rate for **{FRIENDLY.get(feat, feat).lower()}** is **{hi}** at **{g.loc[hi, 'rate']:.0%}** "
        f"(n={int(g.loc[hi, 'n'])}), and the model pushes that group's score by **{g.loc[hi, 'push']:+.2f}** on average. "
        "When both charts rise and fall together, the model has learned what the data shows."
    )


# ----------------------------------------------------------------------------
# Screen
# ----------------------------------------------------------------------------
def _body():
    te = get_test()
    if te is None:
        nb = M["meta"]["test_metrics"]
        st.info("The lab needs the customers the model never saw. Copy Telco_Customer_Churn_Preprocessed.csv next to "
                "app.py to unlock the curves, the flag-line explorer and the feature views. "
                "These are the notebook's test results in the meantime.")
        cols = st.columns(6)
        for c, k in zip(cols, ["Recall", "Precision", "F1", "Accuracy", "ROC-AUC", "PR-AUC"]):
            c.metric(k, f"{nb[k]:.3f}")
        return
    ok, _ = split_check(te)
    if not ok:
        st.warning("This CSV does not reproduce the notebook's test split, so the numbers below may differ from the report.")
    t1, t2, t3 = st.tabs(["Performance", "Flag line and value", "What the model learned"])
    with t1:
        _performance(te)
    with t2:
        _threshold_value(te)
    with t3:
        _learned(te)


def render():
    run_fragment(_body)
