"""Plan 71 E3b: what was added before the programs of MUTOS-plus were linked again (with plan 69 J5).

  libc  signal() up to 22 and the job control members (libc/include/signal.h, jobctl.h); 1..15 and unchanged programs as before
  c2    F9: the heap must not wrap or run into the stack (the output was cut silently, status 0), -DC2_UNFIXED_F9 = old
  nroff binary patch of the MUTOS nroff (userspace/nroff): SIGSEGV on the EM1024 for text longer than one sheet

Host: tools/userspace/hostcc.py and m8krun.  The kernel side of job control is tested in test_plus_d_jobs.py."""
import hashlib
import importlib.util
import os
import pathlib
import random
import shutil
import struct
import subprocess
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

for d in ("tools/plus", "tools/kernel", "tools/userspace"):
    sys.path.insert(0, str(PROJECT_ROOT / d))
import basisbau as B   # noqa: E402
import hostcc as H     # noqa: E402
import libcbau         # noqa: E402
import objformat as O  # noqa: E402

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="libc, c2, nroff of MUTOS-plus")


def _lies(p):
    with open(p, "rb") as f:
        return f.read()


def _plus(*t):
    return pfade.pfad("userspace", *t, system="plus")


def _nroff_modul():
    s = importlib.util.spec_from_file_location("nroff_patch", str(_plus("nroff", "patch.py")))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def werkzeug():
    try:
        return H.Werkzeug()
    except (H.Fehlt, RuntimeError) as e:
        pytest.skip("emulator or disks missing: %s" % e)


# ---------------------------------------------------------------- libc
def test_libc_members_and_order():
    m = O.Archiv.lesen(_lies(libcbau.fertig_pfad("libc"))).mitglieder
    n = [x.name.decode()[:-2] for x in m]
    assert [x for x in n if x in B.LIBC_JOBS] == list(B.LIBC_JOBS)
    assert n.index("sigvec") < n.index("sigblock") < n.index("signal") < n.index("cerror") < n.index("csv")


def test_libc_einfuegen():
    ms = [O.Mitglied(b"signal.o", 7, 1, 2, 0o644, b"SS", b""), O.Mitglied(b"z.o", 8, 3, 4, 0o644, b"Z", b"\0")]
    neu = O.Archiv.lesen(B.libc_einfuegen(O.Archiv(ms).schreiben(), {"a": b"AAA", "b": b"BB"})).mitglieder
    assert [m.name for m in neu] == [b"a.o", b"b.o", b"signal.o", b"z.o"]
    assert (neu[0].datum, neu[0].uid, neu[0].pad) == (7, 1, b"\0")
    with pytest.raises(ValueError):
        B.libc_einfuegen(B.libc_einfuegen(O.Archiv(ms).schreiben(), {"a": b"A"}), {"a": b"A"})


V7SIG = r"""
#include <signal.h>

int n, m;
h(s) { n += s; signal(s, h); }

main()
{
	int i;

	for (i = 1; i <= NSIG - 2; i++)
		if (i != SIGKILL && signal(i, h) != SIG_DFL)
			m++;
	printf("set %d bad %d\n", i - 1, m);
	printf("old %d\n", signal(SIGTERM, SIG_IGN) == h);
	signal(SIGALRM, h);
	alarm(1);
	pause();
	printf("got %d\n", n);
	printf("23 %d\n", (int)signal(23, SIG_IGN));
	printf("nsig %d\n", NSIG);
	exit(0);
}
"""


def _ohne_marken(s):
    return b"\n".join(z for z in s.split(b"\n") if not z.startswith(b"!"))


def test_v7_signals_as_before(werkzeug, tmp_path):
    """the program sees the delivered <signal.h> and libc.a: 1..15 as V7, NSIG 17"""
    w = werkzeug
    inc = tmp_path / "inc"
    inc.mkdir()
    shutil.copy(str(_plus("libc", "include", "signal.h")), str(inc / "signal.h"))
    q = tmp_path / "p.c"
    q.write_text(V7SIG.replace("<signal.h>", '"signal.h"'))
    d = str(tmp_path / "p")
    H.assemblieren(w, H.uebersetzen(w, str(q), d, c1=str(libcbau.fertig_pfad("c1")), inc=[str(inc)]), "t.o", d)
    H.binden(w, ["t.o"], "t", d, libc=str(libcbau.fertig_pfad("libc")))
    rc, aus = w.lauf(d + "/t", [], d)
    assert rc == 0, aus
    assert aus == "set 15 bad 0\nold 1\ngot 14\n23 -1\nnsig 17\n"


def test_new_header_changes_no_code(werkzeug, tmp_path):
    """a program that uses nothing new compiles to the same assembler text with the shipped and the delivered <signal.h>"""
    w = werkzeug
    erg = []
    for name, kopf in (("alt", w.pfad("include/signal.h")), ("neu", str(_plus("libc", "include", "signal.h")))):
        inc = tmp_path / ("inc_" + name)
        inc.mkdir()
        shutil.copy(kopf, str(inc / "signal.h"))
        q = tmp_path / "p.c"
        q.write_text(V7SIG.replace("<signal.h>", '"signal.h"'))
        erg.append(H.uebersetzen(w, str(q), str(tmp_path / name), inc=[str(inc)], opt=True))
    assert _ohne_marken(erg[0]) == _ohne_marken(erg[1])


# ---------------------------------------------------------------- c2
@pytest.fixture(scope="module")
def c2(werkzeug, tmp_path_factory):
    """c2 of the sources (fixed and -DC2_UNFIXED_F9), linked with the delivered libc.a, and the c1 output of as_code.c"""
    w = werkzeug
    t = tmp_path_factory.mktemp("c2")
    c1, lib = str(libcbau.fertig_pfad("c1")), str(libcbau.fertig_pfad("libc"))
    quelle = str(_plus("c2"))
    erg = {"w": w, "tmp": t}
    # "s..": linked with the SHIPPED libc.a, as the c2 that cut the file was: its floating point printf and its sbrk() without
    # wrap check leave too little room for encode (with the delivered libc.a the same source is complete)
    for name, vor, ld in (("new", "", lib), ("snew", "", w.pfad("lib/libc.a")), ("sold", "#define C2_UNFIXED_F9 1\n", w.pfad("lib/libc.a"))):
        q = t / ("src_" + name)
        shutil.copytree(quelle, str(q), ignore=shutil.ignore_patterns("fertig", "work", "c2x*", "*.tsv"))
        h = (q / "c2.h").read_text(encoding="latin-1")
        (q / "c2.h").write_text(vor + h, encoding="latin-1")
        erg[name] = H.programm_bauen(w, "c2", str(t / name), [str(q / "c20.c"), str(q / "c21.c")], c1=c1, libc=ld)
    d = str(t / "as")
    H.uebersetzen(w, str(_plus("as", "as_code.c")), d, c1=c1)
    erg["as"] = os.path.join(d, "q.s")
    return erg


def _c2(k, prog, eingabe, name):
    d = k["tmp"] / name
    d.mkdir(exist_ok=True)
    shutil.copy(eingabe, str(d / "q.s"))
    rc, aus = k["w"].lauf(prog, ["q.s", "o.s"], str(d))
    return rc, aus, _lies(str(d / "o.s")) if (d / "o.s").exists() else b""


def test_c2_as_encode_complete(c2):
    rc, aus, s = _c2(c2, c2["new"], c2["as"], "ganz")
    assert rc == 0, aus
    assert len(s) > 16000, len(s)


def test_c2_out_of_memory_is_an_error(c2, tmp_path):
    """one function too big for 64 KB: message and status 1 (old: a cut file, status 0, see below)"""
    f = "".join("\tif (a == %d) b[%d] = c + %d; else d = e * %d;\n" % (i, i % 50, i, i) for i in range(900))
    q = tmp_path / "g.c"
    q.write_text("int a, b[50], c, d, e;\nf()\n{\n" + f + "}\n")
    d = str(tmp_path / "g")
    H.uebersetzen(c2["w"], str(q), d, c1=str(libcbau.fertig_pfad("c1")))
    rc, aus, _s = _c2(c2, c2["new"], os.path.join(d, "q.s"), "voll")
    assert rc == 1 and "out of space" in aus, (rc, aus[-300:], len(_s))


def test_c2_short_of_memory_is_reported(c2):
    rc, aus, _s = _c2(c2, c2["snew"], c2["as"], "kurz")
    assert rc == 1 and "out of space" in aus, (rc, aus[-300:], len(_s))


def test_c2_old_cuts_silently(c2):
    """the unfixed c2 reports success although the output is cut"""
    rc, _aus, s = _c2(c2, c2["sold"], c2["as"], "alt")
    assert rc == 0 and len(s) < 16000, (rc, len(s))


def test_cc_reports_c2_failure(c2, werkzeug, tmp_path):
    """cc -O with a c2 that runs out of memory: its message appears and cc keeps the unoptimized (complete) code"""
    r = tmp_path / "root"
    import hostbau
    shutil.copytree(hostbau.wurzel_vorlage(), str(r), symlinks=True)
    shutil.copy(c2["snew"], str(r / "usr" / "lib" / "c2"))
    os.chmod(str(r / "usr" / "lib" / "c2"), 0o755)
    shutil.copy(str(_plus("as", "as_code.c")), str(r / "tmp" / "e.c"))
    for f in _plus("as").glob("*.h"):
        shutil.copy(str(f), str(r / "tmp" / f.name))
    p = subprocess.run([werkzeug.lauf_prog, "--em256", "-r", str(r), "--host-tmp", "/bin/sh", "-c", "cc -c -O e.c; echo rc=$?"],
                       cwd=str(r / "tmp"), capture_output=True, timeout=300)
    aus = (p.stdout + p.stderr).decode("latin-1")
    assert "out of space" in aus and "rc=0" in aus, aus
    assert (r / "tmp" / "e.o").stat().st_size > 1000


# ---------------------------------------------------------------- nroff
def test_nroff_checked_in_is_current():
    b = _nroff_modul().lesen()
    assert b[:2] == b"\xe8\x07"


@pytest.fixture(scope="module")
def nroffdisk(werkzeug, tmp_path_factory):
    import uspace as U
    t = tmp_path_factory.mktemp("nroff")
    r = subprocess.run([U.emu.binary("k1520disktool"), "get", str(U.emu.mutos_disk("a5120_mutos8000_nroff_mfm.hfe")), "*",
                        "--to", str(t / "disk")], capture_output=True)
    if r.returncode:
        pytest.skip("nroff disk missing")
    shutil.copy(str(_plus("man", "fertig", "tab37")), str(t / "disk" / "lib" / "term" / "tab37"))
    return t


def test_nroff_patch_of_the_disk(nroffdisk):
    m = _nroff_modul()
    orig = _lies(str(nroffdisk / "disk" / "bin" / "nroff"))
    assert hashlib.sha256(orig).hexdigest() == m.ORIGINAL
    assert m.patch(orig) == m.lesen()


def _nroff(w, t, prog, em256):
    random.seed(1)
    woerter = "characteristically implementation consideration responsibility telecommunication extraordinarily documentation representative".split()
    with open(str(t / "lang.n"), "w") as f:
        f.write(".hy 14\n" + "".join(" ".join(random.choice(woerter) for _ in range(40)) + "\n.sp\n" for _ in range(60)))
    os.chmod(prog, 0o755)
    cmd = [w.lauf_prog] + (["--em256"] if em256 else []) + ["-r", "/", "--host-tmp", "-m", "/usr/lib=" + str(t / "disk" / "lib"), prog, "lang.n"]
    r = subprocess.run(cmd, cwd=str(t), capture_output=True, timeout=120)
    return r.returncode, r.stdout


@pytest.mark.parametrize("em256", [False, True])
def test_nroff_long_text(werkzeug, nroffdisk, em256):
    """more than one sheet with hyphenation, memory model of the EM1024 (protected) and of the EM256"""
    p = str(nroffdisk / "neu")
    with open(p, "wb") as f:
        f.write(_nroff_modul().lesen())
    rc, aus = _nroff(werkzeug, nroffdisk, p, em256)
    assert rc == 0 and aus.count(b"\n") > 66 * 3, (rc, len(aus))
    assert aus == _nroff(werkzeug, nroffdisk, p, not em256)[1]


def test_nroff_original_crashes_on_em1024(werkzeug, nroffdisk):
    rc, _aus = _nroff(werkzeug, nroffdisk, str(nroffdisk / "disk" / "bin" / "nroff"), False)
    assert rc == 139, rc


def test_delivered_em1024_c2_has_the_room_for_as():
    """the c2 of the EM1024 media is the flat build (E807): as E810 it lacks the room for as/0 (e810bau.FLACH)"""
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import e810bau
    b = (pfade.pfad("userspace", "em1024", "e810", "fertig") / "c2.bin").read_bytes()
    assert e810bau.format_("c2") == "e807" and struct.unpack(">H", b[:2])[0] == 0xE807
