"""Gate G5: the pinned conformance suite (AC-114, AC-119, AC-120). See `conformance/gate.py`."""

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=str(ROOT / ".run" / "G5.json"))
    report = pathlib.Path(ap.parse_args().report)
    report.parent.mkdir(parents=True, exist_ok=True)
    code = subprocess.run([sys.executable, "conformance/gate.py"], cwd=ROOT).returncode
    status = "PASS" if code == 0 else "FAIL"
    report.write_text(json.dumps({"gate": "G5", "status": status, "exit": code}))
    print(f"G5 {status}")
    return code


if __name__ == "__main__":
    sys.exit(main())
