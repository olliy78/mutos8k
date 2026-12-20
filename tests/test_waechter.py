"""Fast guards for the repo itself: tools import/--help, ASCII-only code, mutos_io round trip."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import subprocess
import sys

import pytest

import emu
from conftest import PROJECT_ROOT

CODE_EXT = {".py", ".c", ".h", ".s", ".mac", ".sh", ".dbg"}
CODE_DIRS = ["tools", "tests", "mutos8000", "mutos-plus", "em1024mmu"]     # plan 66: the system trees


def _files(exts, dirs):
    """Checked-in files only (plan 66: the system trees also hold build output such as disks/gebaut and work/)."""
    for d in dirs:
        assert (PROJECT_ROOT / d).is_dir(), d       # a missing directory would silently check nothing
        out = subprocess.run(["git", "-C", str(PROJECT_ROOT), "ls-files", "--", d], capture_output=True, text=True, check=True).stdout
        for rel in out.split():
            if os.path.splitext(rel)[1] in exts and os.path.isfile(PROJECT_ROOT / rel):
                yield str(PROJECT_ROOT / rel)


def test_no_non_ascii_in_code():
    bad = []
    for p in _files(CODE_EXT, CODE_DIRS):
        data = open(p, "rb").read()
        if re.search(rb"[\x80-\xff]", data):
            bad.append(os.path.relpath(p, PROJECT_ROOT))
    assert not bad, "non-ASCII characters in code: %s" % bad


def test_python_tools_compile():
    import py_compile
    for p in _files({".py"}, ["tools", "mutos8000/mutos_io", "mutos-plus/mutos_io"]):
        py_compile.compile(p, doraise=True)


# scripts that have an argparse interface and must answer --help without touching the emulator
HELP_SCRIPTS = ["tools/disks/bau_alle.py", "tools/disks/bau_aus_archiv.py", "tools/disks/bau_8x512.py",
                "tools/disks/bau_ladediskette.py", "tools/disks/bau_wurzel.py", "tools/disks/archiv_erzeugen.py",
                "tools/disks/best_of.py", "tools/disks/mutos_patch.py", "tools/disks/m8kroot_lesen.py",
                "tools/kernel/gesamtbau.py", "tools/kernel/linkbau.py", "tools/kernel/rundlauf_gast.py"]


@pytest.mark.parametrize("script", HELP_SCRIPTS)
def test_script_help(script):
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / script), "--help"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_emulator_lookup_consistent():
    assert emu.repo() == str(PROJECT_ROOT)
    assert emu.fehlt() == (emu.emulator() is None)


@pytest.mark.parametrize("teile", [("mutos_io",), ("mutos_io", "cpa")], ids=["mutos_io", "cpa"])
def test_mutos_io_roundtrip(teile):
    """mutos_io/build.py --check: M80 build of the U880 source == committed mutosio.bin (77 = no toolchain); for plus also the CP/A port."""
    if emu.fehlt():
        pytest.skip("emulator project not found")
    if "cpa" in teile and pfade.system() != "plus":
        pytest.skip("CP/A port: mutos-plus only")
    r = subprocess.run([sys.executable, "-I", str(pfade.pfad(*teile, "build.py")), "--check"],
                       capture_output=True, text=True, timeout=600)
    if r.returncode == emu.SKIP:
        pytest.skip("CP/M toolchain missing")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
