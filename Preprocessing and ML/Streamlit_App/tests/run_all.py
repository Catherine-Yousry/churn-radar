"""Run every test script and print one line per script. Usage: python tests/run_all.py"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
SCRIPTS = ["test_change_engine.py", "test_all_tabs.py", "test_live_and_layout.py", "test_excel_watch.py"]
failed = 0
for name in SCRIPTS:
    run = subprocess.run([sys.executable, str(HERE / name)], capture_output=True, text=True, cwd=HERE.parent)
    last = [ln for ln in run.stdout.splitlines() if ln.strip()][-1:] or ["(no output)"]
    status = "PASS" if run.returncode == 0 else "FAIL"
    failed += run.returncode != 0
    print(f"{status}  {name:28s} {last[0][:80]}")
    if run.returncode != 0:
        print(run.stderr[-1500:])
sys.exit(1 if failed else 0)
