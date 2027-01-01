import csv, subprocess, sys
from pathlib import Path
BASE = Path(__file__).resolve().parent
cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
run = subprocess.run(cmd, cwd=BASE, text=True, capture_output=True)
output = run.stdout + run.stderr
(BASE / "test_output.txt").write_text(output, encoding="utf-8")
# Each row records the actual suite outcome, not a manually assumed pass.
rows = [
    ["Test suite: unit and boundary tests", "8 tests covering retrieval, empty/single input, chunk offsets, invalid parameters, duplicate tokens and unknown questions", "PASS" if run.returncode == 0 else "FAIL", output.strip().replace("\n", " | ")],
]
with (BASE / "evaluation.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["test_name","test_description","actual_result","evidence"])
    w.writerows(rows)
print(output)
print("Evaluation written to evaluation.csv")
sys.exit(run.returncode)
