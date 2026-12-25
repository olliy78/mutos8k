"""Static against dynamic timing of the EM1024/MMU board (tools/em1024/reserven.py); needs the net model test binaries."""
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("args", [[], ["--tempo", "7"], ["--tempo", "8"], ["--sonde"], ["--sonde", "--tempo", "8"]], ids=" ".join)
def test_measured_margins_not_below_static(args):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "em1024" / "reserven.py"), *args], capture_output=True, text=True, timeout=600)
    if r.returncode == 77:
        pytest.skip(r.stderr.strip())
    assert r.returncode == 0, r.stdout + r.stderr
