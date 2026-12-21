"""Demo-Mix: frische Aufnahme (1008–1010, 2001–2002) + mittlerer/später Verlauf (2011–2016)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _run(name: str) -> None:
    path = HERE / name
    print(f"\n=== {name} ===\n")
    subprocess.run([sys.executable, str(path)], check=True)


def main() -> None:
    _run("_reset_admission_demo_patients.py")
    _run("_seed_six_stationaer.py")
    _run("_restore_test_patient_pdfs.py")
    print("\nDemo-Mix fertig.")


if __name__ == "__main__":
    main()