"""Guest tests of the V7 additions (plan 45 section 7): one test per userspace/ergaenzung/NAME/test.

The directories are found by themselves -- a program agent adds nothing here.  Marker `gast`: needs the emulator
project (skipped without it).  Each program is built in the guest (cc -O -s) and tests/befehle.sh is compared with
test/erwartet.txt (python3 -I tools/userspace/erg.py alles NAME).
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

ERG = PROJECT_ROOT / "tools" / "userspace" / "erg.py"
PROGRAMME = [n for n in pfade.eintraege("userspace", "ergaenzung") if pfade.pfad("userspace", "ergaenzung", n, "test", "befehle.sh").is_file()]


@pytest.mark.gast
@pytest.mark.parametrize("name", PROGRAMME)
def test_ergaenzung(name):
    r = subprocess.run([sys.executable, "-I", str(ERG), "alles", name], cwd=PROJECT_ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=1500,
                       env=dict(os.environ))
    if r.returncode == 77:
        pytest.skip("emulator missing")
    assert r.returncode == 0, r.stdout


def test_ergaenzung_ordner_vollstaendig():
    """Host-only: every program directory has source, erg.json and the complete test directory."""
    for p in (pfade.pfad("userspace", "ergaenzung", n) for n in pfade.eintraege("userspace", "ergaenzung")):
        if not p.is_dir():
            continue
        # leftovers of programs that live only on mutos-plus: just an ignored work/ directory
        if {c.name for c in p.iterdir()} <= {"work"}:
            continue
        assert (p / "erg.json").is_file(), p
        assert any(p.glob("*.c")), p
        for f in ("befehle.sh", "erwartet.txt", "herkunft.txt"):
            assert (p / "test" / f).is_file(), (p, f)


@pytest.mark.skipif(pfade.system() != "plus", reason="V7 additions and their builds: mutos-plus only (plan 66)")
def test_v7erg_bauangaben_verteilen_jedes_programm_einmal():
    """Host-only (plan 45 E6): tools/disks/bauangaben_v7erg{1,2,3,4,7}.yaml name every program directory exactly once
    (diffh as /v7/lib/diffh), and every lib file of erg.json exists in erg.LIBDATEIEN."""
    import json
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
    import erg
    gelistet = []
    for n in "12347":          # v7erg7: plan 71 E1 (v7erg5/6 carry the library chain, no program folders)
        for z in (PROJECT_ROOT / "tools" / "disks" / ("bauangaben_v7erg%s.yaml" % n)).read_text().splitlines():
            if z.startswith("bin:"):
                gelistet += z[4:].split()
            if z.startswith("lib:"):
                gelistet += [l for l in z[4:].split() if l == "diffh"]
    # plan 71 E2: erg.json "platte" programs do not fit on the floppies, they are only on the hard disk (bau_wurzel_platte.py)
    ordner = [n for n in pfade.eintraege("userspace", "ergaenzung") if pfade.pfad("userspace", "ergaenzung", n).is_dir()
              and not erg.konfig(n).get("platte")]
    assert sorted(gelistet) == ordner
    for p in (pfade.pfad("userspace", "ergaenzung", n, "erg.json") for n in pfade.eintraege("userspace", "ergaenzung")
              if pfade.pfad("userspace", "ergaenzung", n, "erg.json").is_file()):
        for l in json.loads(p.read_text()).get("lib", []):
            assert l in erg.LIBDATEIEN, (p, l)


@pytest.mark.gast
def test_v7erg_abnahme():
    """Plan 45 E6: mount v7erg1/v7erg2 (disks/gebaut, made by bau_alle.py --v7erg) at /v7 and compare the short calls."""
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "userspace" / "erg_abnahme.py")], cwd=PROJECT_ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=1500, env=dict(os.environ))
    if r.returncode == 77:
        pytest.skip("emulator or v7erg disks missing")
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(pfade.system() != "plus", reason="V7 additions and their builds: mutos-plus only (plan 66)")
def test_ergaenzung_fertig_aktuell():
    """Host (mutos-plus): every program has a checked-in build fertig/NAME.bin whose recorded hashes equal the current
    sources and -- when the emulator is there -- the guest tool chain (erg.py stand); lex also fertig/libl.a.
    After a change: erg.py bau NAME --neu, erg.py ablegen NAME."""
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
    import erg
    wz = erg._werkzeug_oder_none()
    stand = {n: erg.fertig_stand(n, wz) for n in erg.programme()}
    assert {n: s for n, s in stand.items() if s != "aktuell"} == {}
    assert erg._fertig_gueltig(erg.pfad("lex", erg.FERTIG, "libl.a"), erg.libl_hash(), wz)
