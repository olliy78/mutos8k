"""Plan 53 B1a, F3: `main` of `as` (userspace/as/as_main.c) leaves the hash table `loc2[3202]` on the stack uncleared, but hashini()/hashins()/hashfind()
need an all-zero table.  The original gets it from the kernel zeroing the stack segment at exec (kernel/c/sys1.c:304); any other start (host build, a
call from deeper in the stack) does not.  The fix is in as_main.c; -DAS_UNFIXED brings back the old text (tests only).
Host only (gcc -m32, freestanding, the probes in tests/data/as_f3 replace everything but the code under test), no guest run:
 * hash_probe.c: hashini() into a zeroed and into a dirty table -> shows WHY the table must be zero (dirty: "HASHSZ too small").
 * main_probe.c: main() (as_main.c, -Dmain=asmain) called on a stack dirtied beforehand; the stub hashini() looks at the table.
Indirect: this is not a run of the guest `as` on a dirty stack (the kernel does not give one)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
AS = pfade.ort("userspace", "as")
DATA = os.path.join(ROOT, "tests", "data", "as_f3")
CC = ["gcc", "-m32", "-std=gnu89", "-w", "-O0", "-fno-pic", "-fno-pie", "-fno-builtin", "-ffreestanding", "-fno-stack-protector", "-nostdinc",
      "-I", os.path.join(DATA, "inc"), "-I", AS]
LD = ["gcc", "-m32", "-static", "-nostdlib", "-no-pie", "-Wl,--unresolved-symbols=ignore-all"]


def _gcc32():
    try:
        return subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True).returncode == 0
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _gcc32() or shutil.which("objcopy") is None, reason="gcc -m32 / objcopy missing")
OHNE = pytest.mark.xfail(strict=True, reason="error present without the fix")


def _modul(tmp, name, extra=()):
    """compile userspace/as/NAME.c (pre-K&R initialisers `type name[] {` get `=`) into tmp/NAME.o"""
    t = open(os.path.join(AS, name + ".c"), encoding="latin-1").read()
    t = re.sub(r"^((?:struct\s+\w+|int|char)\s+\w+\[\w*\])\s*\{", r"\1 = {", t, flags=re.M)
    c = os.path.join(tmp, name + ".c")
    open(c, "w", encoding="latin-1").write(t)
    subprocess.run(CC + list(extra) + ["-c", c, "-o", os.path.join(tmp, name + ".o")], check=True)
    return os.path.join(tmp, name + ".o")


def _probe(tmp, quelle, objs, extra=()):
    po = os.path.join(tmp, "probe.o")
    subprocess.run(CC + list(extra) + ["-c", os.path.join(DATA, quelle), "-o", po], check=True)
    exe = os.path.join(tmp, "probe")
    subprocess.run(LD + ["-o", exe, po] + objs, check=True)
    return exe


def test_hashtabelle_muss_null_beginnen(tmp_path):
    tmp = str(tmp_path)
    exe = _probe(tmp, "hash_probe.c", [_modul(tmp, "as_hash"), _modul(tmp, "as_tab")])
    assert subprocess.run([exe], timeout=60).returncode == 1            # zeroed table: "CALL" is found
    assert subprocess.run([exe, "x"], timeout=60).returncode == 2       # dirty table: hashins() runs out of slots (fatal)


def _main_rc(tmp, defs):
    am = _modul(tmp, "as_main", list(defs) + ["-Dmain=asmain", "-Dargs=as_args"])
    # the probe defines fatal/oflall/as_args itself
    subprocess.run(["objcopy", "--weaken-symbol=fatal", "--weaken-symbol=oflall", "--weaken-symbol=as_args", am], check=True)
    return subprocess.run([_probe(tmp, "main_probe.c", [am])], timeout=60).returncode


def test_f3_main_mit_behebung_loescht_die_tabelle(tmp_path):
    assert _main_rc(str(tmp_path), []) == 0


@OHNE
def test_f3_ohne_behebung_tabelle_null(tmp_path):
    # with AS_UNFIXED main() hands hashini() the dirty stack as its table (exit code 3)
    assert _main_rc(str(tmp_path), ["-DAS_UNFIXED"]) == 0


def test_f3_fehler_ohne_behebung_zeigt_sich(tmp_path):
    assert _main_rc(str(tmp_path), ["-DAS_UNFIXED"]) == 3
