"""Local scoring server for the live Excel sheet (churn_live.xlsx).

Run it:   python score_server.py        (or double-click start_scoring_server.bat on Windows)
Leave the window open while you use the sheet. Close it to stop.

Excel asks   http://127.0.0.1:8765/score?gender=Male&tenure=4&...   and gets back the score times 10000
(for example 8924 means 0.8924). Sending the score as a whole number keeps it safe on computers that
use a comma as the decimal sign. A reply of -1 means one of the fields is missing or not understood.
It only listens on this computer (127.0.0.1), so nobody else on the network can reach it.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import joblib
import pandas as pd

HERE = Path(__file__).parent
HOST, PORT = "127.0.0.1", 8765

MODEL = HERE / "churn_model.pkl" if (HERE / "churn_model.pkl").exists() else HERE.parent / "churn_model.pkl"
ART = joblib.load(MODEL)
PIPE, FEATS, THR = ART["model"], list(ART["features"]), float(ART["threshold"])
_PRE = PIPE.named_steps["preprocessor"]
CAT_COLS = list(_PRE.transformers_[1][2])
_ENC = _PRE.named_transformers_["cat"].named_steps["onehot"]
CANON = {c: {str(v).lower(): str(v) for v in vals} for c, vals in zip(CAT_COLS, _ENC.categories_)}
LOCK = threading.Lock()


def _num(text: str) -> float:
    return float(text.strip().replace(",", "."))


def build_row(q: dict) -> dict:
    """Turn the query string into one customer record, or raise ValueError saying what is wrong."""
    get = lambda k: q.get(k, [""])[0].strip()  # noqa: E731
    row = {}
    for c in CAT_COLS:
        value = CANON[c].get(get(c).lower())
        if value is None:
            raise ValueError(f"{c}: '{get(c)}' is not one of {sorted(CANON[c].values())}")
        row[c] = value
    senior = {"1": 1, "0": 0, "yes": 1, "no": 0, "true": 1, "false": 0}.get(get("SeniorCitizen").lower())
    if senior is None:
        raise ValueError("SeniorCitizen must be 0 or 1")
    row["SeniorCitizen"] = senior
    try:
        tenure, monthly = int(round(_num(get("tenure")))), _num(get("MonthlyCharges"))
    except ValueError:
        raise ValueError("tenure and MonthlyCharges must be numbers") from None
    if tenure < 0 or monthly < 0:
        raise ValueError("tenure and MonthlyCharges cannot be negative")
    row["tenure"], row["MonthlyCharges"] = tenure, monthly
    if get("TotalCharges"):
        try:
            row["TotalCharges"] = _num(get("TotalCharges"))
        except ValueError:
            raise ValueError("TotalCharges must be a number or empty") from None
    else:  # empty: estimate it, the same way the Streamlit app does
        row["TotalCharges"] = tenure * monthly if tenure > 0 else float("nan")
    return row


def score(q: dict) -> float:
    row = build_row(q)
    with LOCK:
        return float(PIPE.predict_proba(pd.DataFrame([row])[FEATS])[:, 1][0])


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: str, code: int = 200, kind: str = "text/plain"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        q = parse_qs(url.query, keep_blank_values=True)
        if url.path == "/health":
            return self._send("ok")
        if url.path in ("/score", "/predict"):
            try:
                p = score(q)
            except ValueError as exc:
                if url.path == "/score":
                    print(f"  rejected: {exc}")
                    return self._send("-1")
                return self._send(json.dumps({"error": str(exc)}), 400, "application/json")
            if url.path == "/score":
                return self._send(str(int(round(p * 10000))))
            state = "Likely to leave" if p >= THR else "Likely to stay"
            return self._send(json.dumps({"score": round(p, 4), "state": state, "flag_line": THR}), 200, "application/json")
        return self._send("not found", 404)

    def log_message(self, *args):  # keep the window quiet
        pass


if __name__ == "__main__":
    print(f"Scoring server ready on http://{HOST}:{PORT}  (flag line {THR:.2f})")
    print("Leave this window open while you use churn_live.xlsx. Press Ctrl+C to stop.")
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
