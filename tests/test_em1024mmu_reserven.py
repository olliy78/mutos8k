"""Static against dynamic timing of the EM1024/MMU board (tools/em1024/reserven.py); needs the net model test binaries."""
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_measured_margins_not_below_static():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "em1024" / "reserven.py")], capture_output=True, text=True, timeout=600)
    if r.returncode == 77:
        pytest.skip(r.stderr.strip())
    assert r.returncode == 0, r.stdout + r.stderr
