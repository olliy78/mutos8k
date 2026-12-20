"""W9d guard: the system-disk table, templates, header sources and the guide stay consistent (host only; exit 77 = skip without emulator).

`w9d.py --check` does the work: table parses, every program of the table has a w9c job, every libc member has a source, the guide
quotes every template verbatim, the 14 headers equal the original usr disk byte for byte (when the original disks are present)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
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
    vorl = pfade.ort("userspace", "systemsatz", "vorlagen")
    for n in sorted(os.listdir(vorl)):
        assert open(os.path.join(vorl, n)).read() in guide, n


def test_libc_dates_are_the_shipped_member_dates(tmp_path):
    """W8b: userspace/libc/libc.dates = the date fields of the member headers of the shipped libc.a (the build sets them with settime + `ar q`)."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "kernel"))
    sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
    import objformat as O
    import uspace as U
    try:
        U.pruefe()
        ar = O.Archiv.lesen(U.libc_archiv(str(tmp_path)))
    except U.Fehlt:
        pytest.skip("emulator or disk missing")
    dat = [l.split() for l in open(pfade.ort("userspace", "libc", "libc.dates")) if l.strip()]
    assert [(m.name.decode(), m.datum) for m in ar.mitglieder] == [(n, int(t)) for n, t in dat]
    assert {(m.uid, m.gid, m.mode) for m in ar.mitglieder} == {(0, 1, 0o100664)}
