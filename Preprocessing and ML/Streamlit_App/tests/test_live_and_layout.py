from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
import warnings; warnings.filterwarnings("ignore")
import sys, io, re, logging, numpy as np, pandas as pd
sys.path.insert(0, ROOT); logging.disable(logging.CRITICAL)
from streamlit.testing.v1 import AppTest
import changes
APP = ROOT + "/app.py"
def ok(at, tag): assert not at.exception, f"{tag}: {[e.value for e in at.exception]}"; print("OK ", tag)
def run(at): return at.run()
def btn(at, label): return [b for b in at.button if b.label == label][0]
def labels(at): return [(m.label, m.value) for m in at.metric]
def md(at): return " ".join(m.value for m in at.markdown)

at = AppTest.from_file(APP, default_timeout=180).run(); ok(at, "load")
text = md(at)
print("card titles:", re.findall(r'class="ctitle">([^<]+)<', text))
print("removed cards gone:", "The model" not in re.findall(r'class="ctitle">([^<]+)<', text), "| table gone:", "<table" not in text)
print("evidence line:", [re.sub(r"\*\*", "", m.value)[:150] for m in at.markdown if m.value.startswith("Of the ")])

# ---- Live monitor, default: nothing uploaded yet
print("default source:", at.radio(key="live_src").value, "| prompt:", [i.value[:60] for i in at.info if "Upload an Excel" in i.value])
print("stream controls hidden before a file exists:", not any(b.label == "Next customer" for b in at.button))

# ---- sample file: predictions only
at.toggle(key="live_sample").set_value(True); at = run(at); ok(at, "live: sample file")
print("frame rows:", len(at.session_state["live_frame"]), "| labeled:", at.session_state["live_labeled"])
for _ in range(3): btn(at, "Next customer").click(); at = run(at)
ok(at, "live: 3 x next"); print("metrics:", labels(at)[:5])
html = " ".join(m.value for m in at.markdown if "just arrived" in m.value)
print("card shows state:", ("Likely to" in html), "| card hides real outcome:", not any(w in html for w in ("Caught", "Missed", "False alarm", "Correct", "actually")))
tbl = [d for d in at.dataframe]; print("table columns:", list(tbl[-1].value.columns) if tbl else "none")
btn(at, "Skip ahead 100").click(); at = run(at); ok(at, "live: finish sample")
print("final:", [s.value[:140] for s in at.success][-1])
print("no recall/precision metrics in unlabeled mode:", not any(l in ("Running recall", "Leavers caught") for l, _ in labels(at)))

# ---- an uploaded Excel file with no outcomes
te = changes.get_test(); base = te[["customerID"] + changes.FEATS].head(40).reset_index(drop=True)
at.toggle(key="live_sample").set_value(False)
at.file_uploader(key="live_file").set_value(("new_customers.xlsx", changes.to_excel_bytes(base), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
at = run(at); ok(at, "live: uploaded .xlsx"); print("loaded:", at.session_state["live_name"], len(at.session_state["live_frame"]), "rows | labeled:", at.session_state["live_labeled"], "| stream reset:", at.session_state["live_i"] == 0)
btn(at, "Skip ahead 100").click(); at = run(at); ok(at, "live: whole uploaded file")
log = pd.DataFrame(at.session_state["live_log"]); direct = te.head(40)["score"].to_numpy()
print("scores equal the model's:", np.allclose(sorted(log["score"]), sorted(direct), atol=1e-6), "| flagged:", int(log["flag"].sum()), "of", len(log))
print("success:", [s.value[:110] for s in at.success][-1])

# ---- an uploaded CSV that DOES have a Churn column: outcomes become known
lab = base.assign(Churn=te.head(40)["churned"].map({0: "No", 1: "Yes"}).to_numpy())
at.file_uploader(key="live_file").set_value(("with_outcomes.csv", lab.to_csv(index=False).encode(), "text/csv")); at = run(at); ok(at, "live: uploaded csv with Churn")
print("labeled:", at.session_state["live_labeled"], "| caption:", [c.value[:70] for c in at.caption if "Churn column" in c.value])
btn(at, "Skip ahead 100").click(); at = run(at); ok(at, "live: labeled file complete"); print("metrics:", labels(at)[:6]); print("success:", [s.value[:100] for s in at.success][-1])

# ---- bad files must not crash
bad = base.drop(columns=["Contract"])
at.file_uploader(key="live_file").set_value(("bad.csv", bad.to_csv(index=False).encode(), "text/csv")); at = run(at); ok(at, "live: file missing a column")
print("   error shown:", [e.value for e in at.error][-1][:80])
at.file_uploader(key="live_file").set_value(("junk.csv", b"\x00\x01 not a table", "text/csv")); at = run(at); ok(at, "live: junk file")

# ---- back to the known-outcome validation source: must still reproduce the notebook
at.radio(key="live_src").set_value("Test customers with known outcomes"); at = run(at); ok(at, "live: validation source")
for _ in range(15):
    btn(at, "Skip ahead 100").click(); at = run(at)
    if at.session_state["live_i"] >= 1409: break
ok(at, "live: validation complete")
log = pd.DataFrame(at.session_state["live_log"]); c = log.outcome.value_counts().to_dict()
print("counts:", c, "| recall", round(c["Caught"] / (c["Caught"] + c["Missed"]), 3), "precision", round(c["Caught"] / (c["Caught"] + c["False alarm"]), 3))
print("success:", [s.value[:130] for s in at.success][-1])
btn(at, "Start over").click(); at = run(at); ok(at, "live: start over"); assert at.session_state["live_i"] == 0 and not at.session_state["live_on"]
print("ALL V3 TESTS PASSED")
