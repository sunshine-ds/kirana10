"""Reproduce analysis locally from the supplied CSV files; do not edit the raw files."""
from pathlib import Path
import subprocess
import sys
root = Path(__file__).resolve().parent
for label, args in [("Answers", ["part_a.py"]), ("Dashboard aggregates", ["build_data.py"]), ("GMV bridge", ["dashboard_bridge.py", "data"]), ("Monthly economics", ["margin_analysis.py", "data"]), ("Independent check", ["crosscheck_part_a.py", "data"]), ("Delivery-time sensitivity", ["delivery_time_sensitivity.py"])]:
    print("\n--- " + label + " ---", flush=True)
    subprocess.run([sys.executable, *args], cwd=root, check=True)
print("\nDone. Generated outputs remain local.")
