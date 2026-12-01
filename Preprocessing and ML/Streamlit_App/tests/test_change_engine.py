from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
import warnings; warnings.filterwarnings("ignore")
import sys, io, os, time, logging, numpy as np, pandas as pd
sys.path.insert(0, ROOT); logging.disable(logging.CRITICAL)
import changes, ui_batch
from changes import read_table, to_excel_bytes, diff_scored

# 1) Excel round trip keeps the data intact
base = ui_batch.template_df()
xl = to_excel_bytes(base); back = read_table(io.BytesIO(xl), "t.xlsx")
print("excel round trip equal:", back.equals(base) or (back.astype(str).values == base.astype(str).values).all(), "| shape", back.shape)

# 2) edit a customer in the 'file' the way a person would in Excel (typed in lower case, even) and compare
edit = back.copy()
i = edit.index[edit["customerID"] == "EXAMPLE-2"][0]
edit.loc[i, "Contract"] = "month-to-month"; edit.loc[i, "tenure"] = 2
d0, n0 = ui_batch.prepare(back); d1, n1 = ui_batch.prepare(edit)
print("notes after lower-case edit:", n1)
s0, s1 = ui_batch.score_file(d0), ui_batch.score_file(d1)
d = diff_scored(s0, s1)
print("changes:\n", d["changes"][["Customer", "Before", "After", "What changed in the file", "move"]].to_string(index=False))
print("up:", list(d["up"]["Customer"]), "| down:", list(d["down"]["Customer"]))

# 3) edit that does NOT cross the line, a flip back down, an identical file, added/removed rows, and a different file
e2 = back.copy(); e2.loc[e2["customerID"] == "EXAMPLE-1", "MonthlyCharges"] = 80.0
x = diff_scored(s0, ui_batch.score_file(ui_batch.prepare(e2)[0])); print("small edit -> up", len(x["up"]), "down", len(x["down"]), "changed", len(x["changes"]))
x = diff_scored(s1, s0); print("flip back -> up", len(x["up"]), "down", list(x["down"]["Customer"]))
x = diff_scored(s0, s0); print("identical -> changed", len(x["changes"]), "mismatch", x["mismatch"])
e3 = pd.concat([back, back.iloc[[0]].assign(customerID="NEW-1")], ignore_index=True).iloc[1:]
x = diff_scored(s0, ui_batch.score_file(ui_batch.prepare(e3)[0])); print("added/removed ->", x["added"], x["removed"], "mismatch", x["mismatch"])
te = changes.get_test(); other = te.head(20)[["customerID"] + changes.FEATS]
x = diff_scored(s0, ui_batch.score_file(ui_batch.prepare(other)[0])); print("unrelated file -> mismatch", x["mismatch"])
# no customerID column: matches by row number
nk0, nk1 = s0.drop(columns="customerID"), s1.drop(columns="customerID")
x = diff_scored(nk0, nk1); print("no customerID ->", list(x["up"]["Customer"]))
# big file speed
big = ui_batch.prepare(pd.concat([te[["customerID"] + changes.FEATS]] * 14, ignore_index=True).assign(customerID=lambda d: [f"C{i}" for i in range(len(d))]))[0]
sb = ui_batch.score_file(big); big2 = big.copy(); big2.loc[big2.index[:500], "Contract"] = "Month-to-month"
t0 = time.time(); xb = diff_scored(sb, ui_batch.score_file(big2)); print(f"19,726 rows compared in {time.time()-t0:.1f}s | flips up {len(xb['up'])}")
