"""W9d guard: the system-disk table, templates, header sources and the guide stay consistent (host only; exit 77 = skip without emulator).

`w9d.py --check` does the work: table parses, every program of the table has a w9c job, every libc member has a source, the guide
quotes every template verbatim, the 14 headers equal the original usr disk byte for byte (when the original disks are present)."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_w9d_check():
    r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "userspace", "w9d.py"), "--check"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 77:
        pytest.skip("emulator missing")
    assert r.returncode == 0, r.stdout + r.stderr


def test_templates_in_guide():
    guide = open(os.path.join(ROOT, "doc", "from_scratch", "09_systemdisketten.md")).read()
    vorl = os.path.join(ROOT, "userspace", "systemsatz", "vorlagen")
    for n in sorted(os.listdir(vorl)):
        assert open(os.path.join(vorl, n)).read() in guide, n
