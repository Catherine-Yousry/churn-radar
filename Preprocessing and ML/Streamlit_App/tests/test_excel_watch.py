from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
import warnings; warnings.filterwarnings("ignore")
import sys; sys.path.insert(0, ROOT)
import os, time, logging, pandas as pd
logging.disable(logging.CRITICAL)
from streamlit.testing.v1 import AppTest
APP = ROOT + "/app.py"; F = ROOT + "/customers_watch.xlsx"
if os.path.exists(F): os.remove(F)
def ok(at, tag): assert not at.exception, f"{tag}: {[e.value for e in at.exception]}"; print("OK ", tag)
def bump(): t = time.time() + bump.n; os.utime(F, (t, t)); bump.n += 2
bump.n = 2
def edit(**kw):
    df = pd.read_excel(F, engine="openpyxl"); i = df.index[df["customerID"] == "DEMO-FLIP"][0]
    for k, v in kw.items(): df.loc[i, k] = v
    df.to_excel(F, index=False, engine="openpyxl"); bump()
def msgs(at): return {"error": [e.value for e in at.error], "success": [e.value for e in at.success], "warning": [e.value for e in at.warning], "info": [e.value[:70] for e in at.info]}

at = AppTest.from_file(APP, default_timeout=180).run(); ok(at, "load")
print("toast attribute available:", hasattr(at, "toast"))
[b for b in at.button if b.key == "watch_make"][0].click(); at.run(); ok(at, "create sample file"); assert os.path.exists(F)
print("sample file rows:", len(pd.read_excel(F, engine="openpyxl")))
at.toggle(key="watch_on").set_value(True); at.run(); ok(at, "watch on: baseline")
print("   baseline customers:", len(at.session_state["watch_cur"]), "| log:", len(at.session_state["watch_log"]), "| info:", [i for i in msgs(at)["info"] if "Baseline" in i])

edit(Contract="Month-to-month"); at.run(); ok(at, "edit: One year -> Month-to-month")
m = msgs(at); print("   errors:", [e for e in m["error"] if "Warning" in e]); 
ev = at.session_state["watch_log"][0]["diff"]; print("   flips up:", list(ev["up"]["Customer"])); print("   ", ev["up"][["Before", "After", "What changed in the file"]].to_dict("records"))
if hasattr(at, "toast"): print("   toast:", [t.value for t in at.toast])

at.run(); ok(at, "rerun with no file change"); print("   log still 1 entry:", len(at.session_state["watch_log"]) == 1)

edit(Contract="One year"); at.run(); ok(at, "edit back")
print("   success:", [s for s in msgs(at)["success"] if "moved" in s], "| log:", len(at.session_state["watch_log"]))

edit(Contract=" month-to-month "); at.run(); ok(at, "edit typed in lower case with spaces")
print("   flips up:", list(at.session_state["watch_log"][0]["diff"]["up"]["Customer"]), "| unseen-value warnings:", [w for w in msgs(at)["warning"] if "not seen" in w])

edit(MonthlyCharges=95.0); at.run(); ok(at, "edit that stays flagged")
print("   info:", [i for i in msgs(at)["info"] if "edited" in i or "crossed" in i])

# broken saves must not crash or lose the baseline
good = open(F, "rb").read(); open(F, "wb").write(b"not an excel file"); bump(); at.run(); ok(at, "half-saved/garbage file")
print("   warning:", [w[:60] for w in msgs(at)["warning"] if "Could not read" in w], "| baseline kept:", at.session_state["watch_cur"] is not None)
df = pd.read_excel(__import__("io").BytesIO(good), engine="openpyxl"); df.drop(columns=["Contract"]).to_excel(F, index=False, engine="openpyxl"); bump(); at.run(); ok(at, "file missing a column")
print("   warning:", [w[:70] for w in msgs(at)["warning"] if "Could not read" in w])
open(F, "wb").write(good); bump(); at.run(); ok(at, "file restored")
print("   error cleared:", at.session_state["watch_error"] is None, "| log:", len(at.session_state["watch_log"]))

at.text_input(key="watch_path").set_value("/nope/missing.xlsx"); at.run(); ok(at, "missing file path"); print("   warning:", [w for w in msgs(at)["warning"] if "not found" in w])
at.text_input(key="watch_path").set_value(F); at.run(); ok(at, "back to the real path: baseline resets"); print("   log after reset:", len(at.session_state["watch_log"]))
at.toggle(key="watch_on").set_value(False); at.run(); ok(at, "watch off")

# Score-a-file tab: a second version of the file arrives -> diff against the first
at.toggle(key="batch_demo").set_value(True); at.run(); ok(at, "batch demo (first version)")
cur = at.session_state["batch_cur"].copy(); first = cur.index[cur["flagged"]][0]
older = cur.copy(); older.loc[first, "flagged"] = False; older.loc[first, "score"] = 0.30
at.session_state["batch_cur"] = older; at.session_state["batch_sig"] = ("stale",); at.run(); ok(at, "batch: new version compared with an older one")
print("   batch diff flips up:", list(at.session_state["batch_diff"]["up"]["Customer"]), "| error shown:", [e for e in msgs(at)["error"] if "Warning" in e])
os.remove(F); print("ALL WATCH TESTS PASSED")
