"""About the model: how a customer becomes a score, how the model was chosen, and what to keep in mind."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.metrics import average_precision_score, roc_auc_score

from core import CHART_KW, FEATS, M, NEUTRAL, TEAL, THR, get_test, metrics_at, style

# Numbers copied from the notebook (section 9, validation set at the 0.50 flag line).
# They are not stored in the model file, so update them here if you rerun the notebook.
VALIDATION_RECALL = {
    "Tuned CatBoost": 0.78, "Tuned LightGBM": 0.77, "Tuned Random Forest": 0.72,
    "Tuned XGBoost": 0.68, "Tuned Logistic Regression": 0.67,
}
HIDDEN_PARAMS = {"thread_count", "verbose", "allow_writing_files"}


def _describe(step) -> str:
    kind = type(step).__name__
    if kind == "SimpleImputer":
        return f"Fill gaps with the {str(step.strategy).replace('_', ' ')}"
    if kind == "StandardScaler":
        return "Scale to mean 0, spread 1"
    if kind == "OneHotEncoder":
        return "One-hot encode" + (", ignore unseen values" if step.handle_unknown == "ignore" else "")
    return kind


def _box(title: str, lines: list[str]) -> str:
    body = "".join(f'<div style="font-size:13px;opacity:.8;margin-top:4px">{ln}</div>' for ln in lines)
    return ('<div style="flex:1;min-width:150px;border:1px solid rgba(128,128,128,.4);border-radius:12px;padding:12px 14px">'
            f'<div style="font-weight:700">{title}</div>{body}</div>')


def _pipeline_html() -> str:
    pre, cb = M["pre"], M["cb"]
    params = cb.get_params()
    boxes = [_box("Customer record", [f"{len(FEATS)} fields", "Nothing is engineered by hand"])]
    for name, tr, cols in pre.transformers_:
        if name == "remainder" or not hasattr(tr, "steps"):
            continue
        kind = "Numbers" if name == "num" else "Categories"
        boxes.append(_box(f"{kind} ({len(cols)})", [_describe(s) for _, s in tr.steps]))
    boxes.append(_box("CatBoost", [f"{cb.tree_count_ if hasattr(cb, 'tree_count_') else params.get('iterations')} trees, "
                                   f"depth {params.get('depth')}", f"Class weights: {params.get('auto_class_weights')}"]))
    boxes.append(_box("Score 0 to 1", [f"Flagged when the score is {THR:.2f} or higher"]))
    arrow = '<div style="align-self:center;opacity:.5;font-size:20px">&rarr;</div>'
    return '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:stretch">' + arrow.join(boxes) + "</div>"


def render():
    meta = M["meta"]
    st.markdown("#### How a customer becomes a score")
    st.markdown(_pipeline_html(), unsafe_allow_html=True)
    st.caption("This diagram is read from the saved model file, so it always describes the model that is actually running.")

    st.markdown("#### How this model was picked")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown(
            "1. **Split once.** 60% to train, 10% to validate, 10% for feature importance, and 20% kept untouched for the final test.\n"
            "2. **Set a bar to beat.** A model that says nobody will leave is right 73% of the time and catches no leavers, "
            "so recall became the main metric.\n"
            "3. **Tune five candidates.** Logistic Regression, Random Forest, XGBoost, LightGBM and CatBoost, with 5-fold "
            "cross-validation and 100 random settings for each tree model.\n"
            "4. **Compare on validation.** Ranked by recall at the default 0.50 line. CatBoost came first.\n"
            f"5. **Choose the flag line.** On validation data only: the highest precision that keeps recall at 80% or more. "
            f"That gave **{THR:.2f}**.\n"
            "6. **Refit and test once.** The chosen model was refit on the 80% of data that is not the test set, then "
            "scored on the 20% test set a single time."
        )
    with right:
        names = list(VALIDATION_RECALL)
        fig = go.Figure(go.Bar(
            x=list(VALIDATION_RECALL.values()), y=[n.replace("Tuned ", "") for n in names], orientation="h",
            marker_color=[TEAL if n == "Tuned CatBoost" else NEUTRAL for n in names],
            text=[f"{v:.2f}" for v in VALIDATION_RECALL.values()], textposition="outside", cliponaxis=False))
        style(fig, height=280, margin=dict(l=0, r=40, t=10, b=0), yaxis=dict(autorange="reversed"),
              xaxis=dict(title="Recall on validation data at 0.50", showgrid=False, range=[0, 1]))
        st.plotly_chart(fig, key="about_chart_1", config={"displayModeBar": False}, **CHART_KW)
        st.caption("From the notebook, section 9.")

    st.markdown("#### The settings and the numbers")
    a, b = st.columns(2, gap="large")
    with a:
        params = {k: v for k, v in M["cb"].get_params().items() if k not in HIDDEN_PARAMS}
        st.dataframe(pd.DataFrame({"Setting": list(params), "Value": [str(v) for v in params.values()]}),
                     hide_index=True, height=360)
    with b:
        te = get_test()
        tm = meta["test_metrics"]
        rows = {"Recall": "Recall", "Precision": "Precision", "F1": "F1", "Accuracy": "Accuracy",
                "ROC-AUC": "ROC-AUC", "PR-AUC": "PR-AUC"}
        table = pd.DataFrame({"Metric": list(rows), "Notebook test": [round(tm[k], 3) for k in rows.values()]})
        if te is not None:
            m = metrics_at(te["churned"], te["score"], THR)
            now = [m["recall"], m["precision"], m["f1"], m["accuracy"],
                   roc_auc_score(te["churned"], te["score"]), average_precision_score(te["churned"], te["score"])]
            table["Recomputed here"] = [round(v, 3) for v in now]
        st.dataframe(table, hide_index=True)
        st.caption(f"Model: {meta['model_name']}. Random seed {meta['random_state']}. "
                   f"Flag line chosen by: {meta['threshold_selection_metric']}.")

    st.markdown("#### Read this before trusting it")
    st.markdown(
        "- **The score is not a probability.** The model weights leavers more heavily during training, so scores run "
        "higher than real churn rates. Use it to rank customers, not to say \"61% will leave\".\n"
        f"- **About half the flags are false alarms.** Precision is near {meta['test_metrics']['Precision']:.2f} by design, "
        "because the project chose to catch most leavers first. Every false alarm is a retention offer that was not needed.\n"
        "- **One public dataset.** It has 7,043 telecom customers. The patterns say what happened in this data, "
        "not what a specific operator should expect.\n"
        "- **Levers show association, not cause.** The what-if tool re-scores a customer with one field changed. "
        "It does not prove that changing a contract would keep them.\n"
        "- **The test set was used once.** Model choice and the flag line were decided on validation data, so the test "
        "numbers are an honest estimate for new customers like these."
    )
