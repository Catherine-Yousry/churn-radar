from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
import warnings; warnings.filterwarnings("ignore")
import sys, io, time, numpy as np, pandas as pd, joblib
sys.path.insert(0, ROOT)
from streamlit.testing.v1 import AppTest
APP = ROOT + "/app.py"

def run(at=None):
    at = at or AppTest.from_file(APP, default_timeout=180)
    return at.run()

def ok(at, tag):
    assert not at.exception, f"{tag}: {[e.value for e in at.exception]}"
    print("OK ", tag)

at = run(); ok(at, "first load, all five tabs")
print("top-level tabs:", [t.label for t in at.tabs][:5])
print("sidebar widgets:", len(at.sidebar.button), "buttons,", len(at.sidebar.slider), "sliders,", len(at.sidebar.toggle), "toggles,", len(at.sidebar.radio), "radios")

# --- Customer tab still behaves
at.session_state["prev_p"]
direct_row = dict(gender="Male", SeniorCitizen=0, Partner="No", Dependents="No", tenure=4, PhoneService="Yes", MultipleLines="No",
  InternetService="Fiber optic", OnlineSecurity="No", OnlineBackup="No", DeviceProtection="No", TechSupport="No",
  StreamingTV="Yes", StreamingMovies="Yes", Contract="Month-to-month", PaperlessBilling="Yes", PaymentMethod="Electronic check",
  MonthlyCharges=89.95, TotalCharges=4*89.95)
art = joblib.load(ROOT + "/churn_model.pkl")
d = float(art["model"].predict_proba(pd.DataFrame([direct_row])[art["features"]])[:,1][0])
assert abs(d - at.session_state["prev_p"]) < 1e-9; print("OK  customer score == direct pipeline call", round(d,4))
for lab in ("Settled two-year DSL", "Senior on a high bill"):
    [b for b in at.button if b.label == lab][0].click(); at = run(at); ok(at, "preset " + lab)
at.slider(key="w_tenure").set_value(30); at = run(at); ok(at, "tenure slider")
[b for b in at.button if b.label.startswith("Draw")][0].click(); at = run(at); ok(at, "draw real customer")
at.toggle(key="reveal").set_value(True); at = run(at); ok(at, "reveal")

# --- Live monitor (validation source: the unseen test customers)
at.radio(key="live_src").set_value("Test customers with known outcomes"); at = run(at); ok(at, "live: switch to the known-outcome source")
nxt = [b for b in at.button if b.label == "Next customer"][0]
for _ in range(3): nxt.click(); at = run(at); nxt = [b for b in at.button if b.label == "Next customer"][0]
ok(at, "live: 3 x next customer"); print("   seen:", at.session_state["live_i"], "log:", len(at.session_state["live_log"]))
[b for b in at.button if b.label == "Skip ahead 100"][0].click(); at = run(at); ok(at, "live: skip ahead 100")
print("   seen:", at.session_state["live_i"], "| metrics:", [(m.label, m.value) for m in at.metric if m.label in ("Customers seen","Leavers caught","Leavers missed","False alarms","Running recall")])
# stream toggle + timer tick (force the time gate open)
at.toggle(key="live_on").set_value(True); at.session_state["live_ts"] = 0.0; before = at.session_state["live_i"]; at = run(at); ok(at, "live: stream on")
print("   advanced by the tick:", at.session_state["live_i"] - before)
# run to the end and compare with the notebook
te_n = None
for _ in range(20):
    [b for b in at.button if b.label == "Skip ahead 100"][0].click(); at = run(at)
    if at.session_state["live_i"] >= 1409: break
ok(at, "live: all customers processed")
print("   final success msg:", [s.value for s in at.success][-1][:120])
log = pd.DataFrame(at.session_state["live_log"]); 
rec = (log.outcome=="Caught").sum()/log.left.sum(); prec = (log.outcome=="Caught").sum()/log.flag.sum()
print("   recall/precision from the stream:", round(rec,3), round(prec,3), "| counts:", log.outcome.value_counts().to_dict())
[b for b in at.button if b.label == "Start over"][0].click(); at = run(at); ok(at, "live: start over"); assert at.session_state["live_i"] == 0

# --- Model lab
at.slider(key="lab_thr").set_value(0.60); at = run(at); ok(at, "lab: threshold 0.60")
met = [(m.label, m.value) for m in at.metric if m.label in ("Recall","Precision","Customers flagged","Leavers missed")]
print("   lab metrics at 0.60:", met)
at.slider(key="lab_thr").set_value(0.05); at = run(at); ok(at, "lab: threshold 0.05")
at.slider(key="lab_thr").set_value(0.95); at = run(at); ok(at, "lab: threshold 0.95 (nobody flagged edge case)")
at.number_input(key="lab_value").set_value(2000); at.slider(key="lab_success").set_value(60); at = run(at); ok(at, "lab: value inputs")
for f in ["Contract", "tenure", "SeniorCitizen", "TotalCharges", "InternetService", "PaymentMethod"]:
    at.selectbox(key="lab_feature").set_value(f); at = run(at); ok(at, "lab: feature explorer " + f)

# --- Batch scoring
at.toggle(key="batch_demo").set_value(True); at = run(at); ok(at, "batch: demo file")
print("   batch metrics:", [(m.label, m.value) for m in at.metric if m.label in ("Customers","Flagged","Monthly bill at risk","Average score")])
print("   batch markdown (perf):", [m.value for m in at.markdown if "Churn column" in m.value][:1])
at.slider(key="batch_min").set_value(0.8); at = run(at); ok(at, "batch: filter 0.8")
at.toggle(key="batch_demo").set_value(False); at = run(at); ok(at, "batch: demo off")
print("ALL V2 TESTS PASSED")
