"""Customer tab: the controls live in the sidebar, the main screen is a grid of live cards."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import (
    ADDONS, ALARM, AMBER, BTN_KW, CATS, CHART_KW, FRIENDLY, INK, PRESETS, TEAL, THR,
    card, card_title, embed, esc, explain, get_test, label_for, score_rows, split_check, style, theme_type,
)


# ----------------------------------------------------------------------------
# Customer state: widgets <-> a raw customer record
# ----------------------------------------------------------------------------
def load_row(r: dict):
    """Push a raw customer record into the widgets."""
    s = st.session_state
    s["w_tenure"] = int(r["tenure"])
    s["w_MonthlyCharges"] = float(min(120.0, max(18.0, r["MonthlyCharges"])))
    for k in ("Contract", "InternetService", "PaymentMethod", "gender"):
        s[f"w_{k}"] = r[k]
    s["w_PaperlessBilling"] = r["PaperlessBilling"] == "Yes"
    s["w_PhoneService"] = r["PhoneService"] == "Yes"
    s["w_MultipleLines"] = r["MultipleLines"] == "Yes"
    for k in ADDONS:
        s[f"w_{k}"] = r[k] == "Yes"
    s["w_Senior"] = bool(r["SeniorCitizen"])
    s["w_Partner"] = r["Partner"] == "Yes"
    s["w_Dependents"] = r["Dependents"] == "Yes"
    total = r.get("TotalCharges")
    s["total_override"] = None if total is None else float(total)


def signature(row: dict):
    return tuple(round(v, 2) if isinstance(v, float) else v for k, v in row.items() if k != "TotalCharges")


def current_row() -> dict:
    s = st.session_state
    yn = lambda b: "Yes" if b else "No"  # noqa: E731
    net_off = s["w_InternetService"] == "No"
    tenure, monthly = int(s["w_tenure"]), round(float(s["w_MonthlyCharges"]), 2)
    total = s.get("total_override")
    if total is None:
        total = tenure * monthly if tenure > 0 else float("nan")
    return dict(
        gender=s["w_gender"], SeniorCitizen=int(s["w_Senior"]), Partner=yn(s["w_Partner"]),
        Dependents=yn(s["w_Dependents"]), tenure=tenure, PhoneService=yn(s["w_PhoneService"]),
        MultipleLines="No phone service" if not s["w_PhoneService"] else yn(s["w_MultipleLines"]),
        InternetService=s["w_InternetService"],
        **{k: "No internet service" if net_off else yn(s[f"w_{k}"]) for k in ADDONS},
        Contract=s["w_Contract"], PaperlessBilling=yn(s["w_PaperlessBilling"]),
        PaymentMethod=s["w_PaymentMethod"], MonthlyCharges=monthly, TotalCharges=float(total),
    )


def _init_state():
    if "w_tenure" not in st.session_state:
        load_row(PRESETS["Fresh fiber line"])
        st.session_state.update(drawn_sig=None, actual=None, drawn_id=None, prev_p=None)


def _load_preset(name: str):
    load_row(PRESETS[name])
    st.session_state["drawn_sig"] = None


def _draw_real():
    r = get_test().sample(1).iloc[0].to_dict()
    load_row(r)
    s = st.session_state
    s["drawn_sig"] = signature(current_row())
    s["actual"], s["drawn_id"], s["reveal"] = int(r["churned"]), r["customerID"], False


def _clear_total():
    st.session_state["total_override"] = None


# ----------------------------------------------------------------------------
# What-if levers
# ----------------------------------------------------------------------------
def _set(**kw):
    return lambda r: r.update(kw)


LEVERS = {
    "One-year contract": (lambda r: r["Contract"] == "Month-to-month", _set(Contract="One year")),
    "Two-year contract": (lambda r: r["Contract"] != "Two year", _set(Contract="Two year")),
    "Add tech support": (lambda r: r["InternetService"] != "No" and r["TechSupport"] != "Yes", _set(TechSupport="Yes")),
    "Add online security": (
        lambda r: r["InternetService"] != "No" and r["OnlineSecurity"] != "Yes", _set(OnlineSecurity="Yes")),
    "Automatic card payment": (
        lambda r: r["PaymentMethod"] != "Credit card (automatic)", _set(PaymentMethod="Credit card (automatic)")),
    "Take $10 off the bill": (
        lambda r: r["MonthlyCharges"] >= 28, lambda r: r.update(MonthlyCharges=round(r["MonthlyCharges"] - 10, 2))),
}


def apply_levers(base_row: dict, names) -> dict:
    r = dict(base_row)
    for name, (ok, fn) in LEVERS.items():
        if name in names and ok(r):
            fn(r)
    return r


# ----------------------------------------------------------------------------
# Hero: the retention signal (HTML, animated, runs in an iframe)
# ----------------------------------------------------------------------------
HERO = """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&family=Figtree:wght@400;600&display=swap" rel="stylesheet">
<style>
:root { --c: #0E7C86; --dur: 3s; --ink: __INK__; }
* { box-sizing: border-box; margin: 0; }
html, body { overflow: hidden; }
body { font-family: 'Figtree', system-ui, sans-serif; color: var(--ink); background: transparent; }
.wrap { display: flex; align-items: center; gap: 22px; padding: 4px 4px; flex-wrap: nowrap; }
.radar { position: relative; width: 150px; height: 150px; flex: none; }
.radar svg { width: 100%; height: 100%; overflow: visible; }
.wave { fill: none; stroke: var(--c); stroke-width: 2; opacity: 0; transform-box: fill-box;
        transform-origin: center; animation: ping var(--dur) ease-out infinite; }
.w2 { animation-delay: calc(var(--dur) / -3); }
.w3 { animation-delay: calc(var(--dur) / -1.5); }
@keyframes ping { 0% { transform: scale(.5); opacity: .55; } 100% { transform: scale(1.18); opacity: 0; } }
.core { fill: var(--c); opacity: .13; }
.rim { fill: none; stroke: var(--c); stroke-width: 3; }
.num { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; }
.num b { font: 800 34px/1 'Bricolage Grotesque', system-ui, sans-serif; color: var(--c); }
.num span { font-size: 11px; opacity: .7; margin-top: 3px; }
.side { flex: 1; min-width: 0; }
.verdict { font: 800 clamp(22px, 5.5vw, 30px)/1.1 'Bricolage Grotesque', system-ui, sans-serif; color: var(--c); }
.gap { margin-top: 6px; font-size: 14px; }
.bars { display: flex; align-items: flex-end; gap: 5px; height: 38px; margin-top: 12px; }
.bars i { width: 12px; border-radius: 3px; background: __TRACK__; transition: background .3s; }
.bars i:nth-child(1) { height: 10px; } .bars i:nth-child(2) { height: 17px; } .bars i:nth-child(3) { height: 24px; }
.bars i:nth-child(4) { height: 31px; } .bars i:nth-child(5) { height: 38px; }
.bars i.on { background: var(--c); }
.reason { margin-top: 8px; font-size: 13px; }
@media (prefers-reduced-motion: reduce) { .wave { animation: none; } }
</style></head><body>
<div class="wrap">
  <div class="radar">
    <svg viewBox="0 0 230 230" aria-hidden="true">
      <circle class="core" cx="115" cy="115" r="72"/>
      <circle class="wave w1" cx="115" cy="115" r="72"/>
      <circle class="wave w2" cx="115" cy="115" r="72"/>
      <circle class="wave w3" cx="115" cy="115" r="72"/>
      <circle class="rim" cx="115" cy="115" r="72"/>
    </svg>
    <div class="num"><b id="val">0.00</b><span>churn risk score</span></div>
  </div>
  <div class="side">
    <div class="verdict" id="verdict">Likely to stay</div>
    <div class="gap">__GAP__</div>
    <div class="bars" id="bars" title="Signal strength: how well this customer is holding on"><i></i><i></i><i></i><i></i><i></i></div>
    <div class="reason">__REASON__</div>
  </div>
</div>
<script>
const FROM = __FROM__, TO = __TO__, THR = __THR__;
const root = document.documentElement.style;
const lerp = (a, b, t) => a + (b - a) * t;
const mix = (a, b, t) => a.map((x, i) => Math.round(lerp(x, b[i], t)));
const TEAL = [14, 124, 134], AMB = [232, 162, 58], ORG = [232, 98, 58], RED = [214, 40, 57];
const colour = v => v < THR ? mix(TEAL, AMB, v / THR) : mix(ORG, RED, Math.min(1, (v - THR) / (1 - THR)));
function paint(v) {
  root.setProperty('--c', 'rgb(' + colour(v).join(',') + ')');
  root.setProperty('--dur', (3.4 - 2.2 * v).toFixed(2) + 's');
  document.getElementById('val').textContent = v.toFixed(2);
  document.getElementById('verdict').textContent = v >= THR ? 'Likely to leave' : 'Likely to stay';
  const lit = Math.max(0, Math.min(5, Math.ceil((1 - v) * 5 - 1e-9)));
  document.querySelectorAll('#bars i').forEach((b, i) => b.classList.toggle('on', i < lit));
}
const calm = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)').matches : false;
if (calm || FROM === TO) { paint(TO); }
else {
  paint(FROM);
  let t0 = null;
  const step = ts => {
    if (t0 === null) t0 = ts;
    const k = Math.min(1, (ts - t0) / 700);
    paint(lerp(FROM, TO, 1 - Math.pow(1 - k, 3)));
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
</script></body></html>"""


def hero_html(p_from: float, p_to: float, reason: str, dark: bool) -> str:
    gap = abs(p_to - THR)
    side = "above" if p_to >= THR else "below"
    return (
        HERO.replace("__FROM__", f"{p_from:.4f}")
        .replace("__TO__", f"{p_to:.4f}")
        .replace("__THR__", f"{THR:.4f}")
        .replace("__INK__", "#E8EDF5" if dark else "#14213D")
        .replace("__TRACK__", "rgba(232, 237, 245, .22)" if dark else "rgba(20, 33, 61, .15)")
        .replace("__GAP__", esc(f"{gap:.2f} {side} the flag line of {THR:.2f}"))
        .replace("__REASON__", esc(reason))
    )


# ----------------------------------------------------------------------------
# Sidebar: the controls
# ----------------------------------------------------------------------------
def sidebar():
    _init_state()
    te = get_test()
    st.markdown("### Customer line")
    st.caption("Change anything. The signal reacts as you go.")
    for name in PRESETS:
        st.button(name, key=f"preset_{name}", on_click=_load_preset, args=(name,), **BTN_KW)
    if te is not None:
        st.button("Draw a real customer the model never saw", on_click=_draw_real, type="primary", **BTN_KW)
    else:
        st.caption("Add the project CSV next to app.py to draw real customers.")

    st.divider()
    st.radio("Contract", CATS["Contract"], key="w_Contract", horizontal=True)
    st.slider("Months with the company", 0, 72, key="w_tenure", on_change=_clear_total)
    st.slider("Monthly bill ($)", 18.0, 120.0, step=0.05, key="w_MonthlyCharges", on_change=_clear_total)
    st.radio("Internet", CATS["InternetService"], key="w_InternetService", horizontal=True)
    st.selectbox("Payment method", CATS["PaymentMethod"], key="w_PaymentMethod")
    st.toggle("Paperless billing", key="w_PaperlessBilling")

    st.divider()
    net_off = st.session_state["w_InternetService"] == "No"
    st.toggle("Phone service", key="w_PhoneService")
    st.toggle("Several phone lines", key="w_MultipleLines", disabled=not st.session_state["w_PhoneService"])
    c1, c2 = st.columns(2)
    for i, k in enumerate(ADDONS):
        (c1 if i % 2 == 0 else c2).toggle(FRIENDLY[k], key=f"w_{k}", disabled=net_off)
    if net_off:
        st.caption("No internet, so no internet add-ons.")

    with st.expander("Household"):
        st.radio("Gender", CATS["gender"], key="w_gender", horizontal=True)
        st.toggle("Senior citizen", key="w_Senior")
        st.toggle("Has a partner", key="w_Partner")
        st.toggle("Has dependents", key="w_Dependents")


# ----------------------------------------------------------------------------
# HTML pieces for the cards
# ----------------------------------------------------------------------------
def _driver_rows(ranked, row, n=6) -> str:
    top = ranked.head(n)
    mx = max(float(top.abs().max()), 1e-9)
    out = []
    for i, (f, v) in enumerate(top.items()):
        colour = ALARM if v > 0 else TEAL
        out.append(
            f'<div class="drow"><span>{esc(label_for(row, f))}</span><div class="dtrack"><div class="dwrap">'
            f'<div class="dbar" style="width:{abs(v) / mx * 100:.0f}%;background:{colour};animation-delay:{i * 0.1:.1f}s">'
            f'</div></div><b>{v:+.2f}</b></div></div>')
    return "".join(out)


def _lever_rows(levers) -> str:
    mx = max(float(levers["delta"].abs().max()), 1e-9)
    out = []
    for i, (name, new, d) in enumerate(zip(levers["lever"], levers["new"], levers["delta"])):
        colour = TEAL if d < 0 else ALARM
        out.append(
            f'<div class="drow"><span>{esc(name)}</span><div class="dtrack"><div class="dwrap">'
            f'<div class="dbar" style="width:{abs(d) / mx * 100:.0f}%;background:{colour};animation-delay:{i * 0.1:.1f}s">'
            f'</div></div><b style="min-width:92px">{d:+.2f} (score {new:.2f})</b></div></div>')
    return "".join(out)


def _flag_html(p: float) -> str:
    colour = ALARM if p >= THR else TEAL
    verdict = "flagged" if p >= THR else "not flagged"
    return (
        f'<div class="flagwrap"><div class="flagtick" style="left:{THR * 100:.0f}%"><span>flag {THR:.2f}</span></div>'
        f'<div class="flagtrack"><div class="dbar" style="width:{p * 100:.0f}%;background:{colour};height:16px"></div></div></div>'
        f'<div class="flagtext">Score {p:.2f}, so this customer is <b>{verdict}</b>.</div>'
        f'<div class="note" style="text-align:center">Customers are flagged from {THR:.2f} up.</div>')


# ----------------------------------------------------------------------------
# Screen
# ----------------------------------------------------------------------------
def render():
    te = get_test()
    _init_state()
    dark = theme_type() == "dark"
    s = st.session_state

    row = current_row()
    p = float(score_rows(pd.DataFrame([row]))[0])
    flagged = p >= THR
    contrib, _ = explain(row)
    ranked = contrib.reindex(contrib.abs().sort_values(ascending=False).index)
    top_feature = ranked.index[0]
    reason = (
        f"Biggest push toward leaving: {label_for(row, top_feature)}."
        if ranked.iloc[0] > 0
        else f"Biggest pull toward staying: {label_for(row, top_feature)}."
    )
    available = [n for n, (ok, _) in LEVERS.items() if ok(row)]
    if available:
        new_scores = score_rows(pd.DataFrame([apply_levers(row, [n]) for n in available]))
        levers = pd.DataFrame({"lever": available, "new": new_scores, "delta": new_scores - p}).sort_values("delta")
    else:
        levers = pd.DataFrame(columns=["lever", "new", "delta"])

    # A real customer was drawn: offer to reveal what actually happened
    if s.get("drawn_sig") and signature(row) == s["drawn_sig"]:
        st.toggle("Reveal what actually happened", key="reveal")
        if s["reveal"]:
            left = s["actual"] == 1
            who = f"Customer {s['drawn_id']}, from the 20% test split the model never trained on."
            if left and flagged:
                st.success(f"This customer left, and the model flagged them. {who}")
            elif left:
                st.error(f"This customer left, and the model missed them. {who}")
            elif flagged:
                st.warning(f"This customer stayed, so this flag was a false alarm. {who}")
            else:
                st.success(f"This customer stayed, and the model did not flag them. {who}")

    # Row 1: signal and flag line
    c1, c2 = st.columns([7, 5], gap="medium")
    with c1:
        with card("hero"):
            card_title("Retention signal")
            prev = s.get("prev_p")
            embed(hero_html(p if prev is None else prev, p, reason, dark), 230)
            s["prev_p"] = p
    with c2:
        with card("flag"):
            card_title("Flag line")
            st.markdown(_flag_html(p), unsafe_allow_html=True)

    # Row 2: why, and what could change it
    c1, c2 = st.columns([5, 7], gap="medium")
    with c1:
        with card("why"):
            card_title("Why this score")
            st.markdown(_driver_rows(ranked, row), unsafe_allow_html=True)
            st.markdown('<div class="note">Red pushes the score toward leaving, teal pulls it toward staying. '
                        'SHAP values from the CatBoost model, in log-odds.</div>', unsafe_allow_html=True)
    with c2:
        with card("levers"):
            card_title("What could change it")
            _levers_card(levers, row, p, flagged)

    # Row 3: every unseen customer on one map, full width
    with card("galaxy"):
        card_title("Galaxy of real customers")
        _galaxy_card(te, row)


def _levers_card(levers, row, p, flagged):
    if levers.empty:
        st.info("This customer already has every lever switched on.")
        return
    st.markdown(_lever_rows(levers), unsafe_allow_html=True)
    all_after = float(score_rows(pd.DataFrame([apply_levers(row, list(levers["lever"]))]))[0])
    if all_after < THR <= p:
        msg = "With every lever switched on, the customer drops under the flag line."
    elif all_after < p:
        msg = "With every lever switched on, the score drops but stays above the flag line." if flagged else "With every lever switched on, the score drops further."
    else:
        msg = "No combination of these levers lowers the score."
    st.markdown(f'<div class="chipres"><b>{p:.2f} to {all_after:.2f}</b><span>{esc(msg)}</span></div>', unsafe_allow_html=True)
    with st.expander("Build your own plan"):
        chosen = [n for n in levers["lever"] if st.toggle(n, key=f"plan_{n}")]
        after = float(score_rows(pd.DataFrame([apply_levers(row, chosen)]))[0])
        st.metric("With your plan", f"{after:.2f}", delta=f"{after - p:+.2f} from {p:.2f} now", delta_color="inverse")
        if chosen and flagged and after < THR:
            st.success("This plan brings the customer under the flag line.")
        elif chosen and after >= THR:
            st.warning("Still above the flag line with this plan.")
    st.markdown('<div class="note">Each bar re-scores this customer with one change. The model shows what customers like this '
                'tend to do, not proof that the change would keep them, and it does not price the lever.</div>',
                unsafe_allow_html=True)


def _galaxy_card(te, row):
    if te is None:
        st.info("Copy Telco_Customer_Churn_Preprocessed.csv next to app.py to see every unseen customer on one map.")
        return
    mode = st.radio("Colour by", ["What happened", "Model score"], horizontal=True, key="galaxy_mode")
    hover = "%{x} months, $%{y:.2f}<br>%{customdata[0]}, %{customdata[1]}<extra></extra>"
    cd = te[["Contract", "InternetService"]].values
    fig = go.Figure()
    if mode == "What happened":
        for flag, name, colour in ((0, "Stayed", TEAL), (1, "Left", ALARM)):
            d = te["churned"] == flag
            fig.add_trace(go.Scatter(
                x=te.loc[d, "tenure"], y=te.loc[d, "MonthlyCharges"], mode="markers", name=name,
                customdata=cd[d.values], hovertemplate=hover, marker=dict(color=colour, size=7, opacity=0.5)))
    else:
        fig.add_trace(go.Scatter(
            x=te["tenure"], y=te["MonthlyCharges"], mode="markers", name="Customers", customdata=cd,
            hovertemplate=hover,
            marker=dict(
                color=te["score"], cmin=0, cmax=1, size=7, opacity=0.6,
                colorscale=[[0, TEAL], [THR, AMBER], [min(THR + 0.001, 1), ALARM], [1, ALARM]],
                colorbar=dict(title="Score"))))
    fig.add_trace(go.Scatter(
        x=[row["tenure"]], y=[row["MonthlyCharges"]], mode="markers", name="This customer",
        marker=dict(symbol="star", size=24, color=INK, line=dict(color="white", width=2)), hoverinfo="skip"))
    style(
        fig, height=380, margin=dict(l=0, r=0, t=10, b=0),
        xaxis=dict(title="Months with the company", showgrid=False),
        yaxis=dict(title="Monthly bill ($)", showgrid=False),
        legend=dict(orientation="h", y=1.1, x=0))
    st.plotly_chart(fig, key="cust_galaxy", config={"displayModeBar": False}, **CHART_KW)

    like = te[(te["Contract"] == row["Contract"]) & (te["InternetService"] == row["InternetService"])]
    net_name = "no internet" if row["InternetService"] == "No" else row["InternetService"]
    if len(like):
        st.markdown(
            f"Of the **{len(like)}** unseen customers on a **{row['Contract'].lower()}** contract with **{net_name}**, "
            f"**{like['churned'].mean():.0%}** left and the model flagged **{(like['score'] >= THR).mean():.0%}** of them.")
    else:
        st.markdown("No unseen customers share this contract and internet type.")
    ok, _ = split_check(te)
    st.markdown(
        f'<div class="note">The star is the customer you are building. These {len(te):,} customers were never used for training'
        + (", and they match the notebook's test split." if ok else ", but they do NOT match the notebook's test split.")
        + "</div>", unsafe_allow_html=True)
