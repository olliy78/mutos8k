"""Plan 71 (F10): c2 compiles the whole assembler with -O, also as_y.c and as_tab.c, whose tables (more than 2000 lines in front of
the first function) did not fit into its 64 KB: "C Optimizer: out of space", and cc went on with the unoptimized code.

  host    all modules of userspace/as with the c2 of the sources; counter-check -DC2_UNFIXED_F10; the text of a module without
          big tables does not change; the assembler built that way assembles its own modules to the same objects
  guest   (hard disk, EM256 and EM1024) `cc -O` of all modules with the c2 that is on the image, no message; the program is that
          of the host build, byte by byte; it assembles its own modules to the same objects
Kernels: $K1520_C2AS_KERNEL / $K1520_C2AS_KERNEL_EM1024, else plus-p10 / plus-m13-em1024.  $C2AS_ARBEIT keeps the work files."""
import os
import pathlib
import shutil
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

for d in ("tools/plus", "tools/kernel", "tools/userspace", "tools/disks"):
    sys.path.insert(0, str(PROJECT_ROOT / d))
import hostcc as H     # noqa: E402
import libcbau         # noqa: E402

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="c2 of MUTOS-plus")
AS = pfade.pfad("userspace", "as", system="plus")
C2 = pfade.pfad("userspace", "c2", system="plus")
E810 = pfade.pfad("userspace", "em1024", "e810", "fertig", system="plus")
MODULE = [z.split()[0][:-2] for z in (AS / "link.txt").read_text().split("\n") if z.strip() and z[0] != "#"]
TABELLEN = ("as_y", "as_tab")


def _c1():
    return str(libcbau.fertig_pfad("c1"))


def _libc():
    return str(libcbau.fertig_pfad("libc"))


@pytest.fixture(scope="module")
def k(tmp_path_factory):
    """the c1 output of every module and the c2 of the sources, with and without F10"""
    try:
        w = H.Werkzeug()
    except (H.Fehlt, RuntimeError) as e:
        pytest.skip("emulator or disks missing: %s" % e)
    t = tmp_path_factory.mktemp("c2as")
    erg = {"w": w, "tmp": t, "s": {}}
    for name, vor in (("neu", ""), ("alt", "#define C2_UNFIXED_F10 1\n")):
        q = t / ("src_" + name)
        shutil.copytree(str(C2), str(q), ignore=shutil.ignore_patterns("fertig", "work", "c2x*", "*.tsv"))
        h = (q / "c2.h").read_text(encoding="latin-1")
        (q / "c2.h").write_text(vor + h, encoding="latin-1")
        erg[name] = H.programm_bauen(w, "c2", str(t / name), [str(q / "c20.c"), str(q / "c21.c")], c1=_c1(), libc=_libc())
    for m in MODULE:
        erg["s"][m] = H.uebersetzen(w, str(AS / (m + ".c")), str(t / m), c1=_c1())
    return erg


def _c2(k, prog, m, aus):
    d = k["tmp"] / m
    rc, text = k["w"].lauf(prog, ["q.s", aus], str(d))
    return rc, text, (d / aus).read_bytes()


@pytest.fixture(scope="module")
def as_host(k):
    """-> (path of the assembler with every module through c2, {module: optimized text}, {module: object of the shipped as})"""
    w, d = k["w"], str(k["tmp"] / "as")
    os.makedirs(d)
    texte, objekte = {}, {}
    for m in MODULE:
        rc, text, s = _c2(k, k["neu"], m, "neu.s")
        assert (rc, text) == (0, ""), (m, text)
        texte[m] = s
        H.assemblieren(w, s, m + ".o", d)
        objekte[m] = pathlib.Path(d, m + ".o").read_bytes()
    H.binden(w, [m + ".o" for m in MODULE], "asn", d, libc=_libc(), strip=True)
    return os.path.join(d, "asn"), texte, objekte


@pytest.mark.parametrize("m", MODULE)
def test_module(k, m):
    rc, text, s = _c2(k, k["neu"], m, "neu.s")
    assert (rc, text) == (0, "")
    # complete: the tables are all there and the module ends as the input does
    ein = k["s"][m]
    assert s.count(b"WV ") >= ein[:ein.find(b"\nE\n")].count(b"WV ")
    assert s.rstrip().split(b"\n")[-1] == ein.rstrip().split(b"\n")[-1]


@pytest.mark.parametrize("m", MODULE)
def test_gegenprobe_ohne_f10(k, m):
    rc, text, s = _c2(k, k["alt"], m, "alt.s")
    if m in TABELLEN:
        assert rc == 1 and "out of space" in text, (rc, text)
    else:                               # no big tables: the change does not show
        assert rc == 0 and s == _c2(k, k["neu"], m, "neu.s")[2]


def test_neuer_assembler_uebersetzt_sich(k, as_host):
    prog, texte, objekte = as_host
    d = k["tmp"] / "selbst"
    d.mkdir()
    for m in MODULE:
        (d / "a.s").write_bytes(texte[m])
        rc, text = k["w"].lauf(prog, ["-u", "-o", m + ".o", "a.s"], str(d))
        assert rc <= 1 and (d / (m + ".o")).read_bytes() == objekte[m], (m, rc, text[:300])


def test_ausgeliefertes_c2_ist_aktuell(k):
    """the c2 on the hard disk image is the one of the sources"""
    assert (E810 / "c2.bin").read_bytes() == pathlib.Path(k["neu"]).read_bytes()
    import bau_wurzel_platte as B
    assert B.C2_AKTUELL["usr/lib/c2"](None) == (E810 / "c2.bin").read_bytes()


# ---------------------------------------------------------------- guest
KERNEL = {"em256": ("K1520_C2AS_KERNEL", "mutos_1216.plus-p10", "em256"),
          "em1024": ("K1520_C2AS_KERNEL_EM1024", "mutos_1216.plus-m13-em1024", "em1024+mapper")}
KETTE = {"cc": "usr/bin/cc", "cpp": "usr/lib/cpp", "c0": "usr/lib/c0", "c1": "usr/lib/c1", "as": "usr/bin/as"}


@pytest.mark.gast
@pytest.mark.parametrize("ziel", sorted(KERNEL))
def test_gast_assembler_bauen(as_host, tmp_path, ziel):
    import hdrun
    var, name, em = KERNEL[ziel]
    kern = os.environ.get(var) or pfade.ort("disks", "gebaut", name)
    if not os.path.isfile(kern):
        pytest.skip("kernel %s missing" % kern)
    dat = {"w/" + f.name: f.read_bytes() for f in AS.iterdir() if f.suffix in (".c", ".h")}
    ausf = []
    if ziel == "em1024":                # the chain of the EM1024 image; c2 is the one every image has
        for n, z in KETTE.items():
            dat[z] = (E810 / (n + ".bin")).read_bytes()
            ausf.append(z)
    m = " ".join(MODULE)
    bef = ["cd /w", "for i in %s; do cc -O -c $i.c || echo bad $i; done >/tmp/cc.log 2>&1" % m,
           "cc -s -o /tmp/asn %s >/tmp/ld.log 2>&1" % " ".join(x + ".o" for x in MODULE),
           "for i in %s; do cc -O -S $i.c; /tmp/asn -u -o x.o $i.s; cmp x.o $i.o && echo same $i; rm -f x.o $i.s; done >/tmp/self.log 2>&1" % m,
           "cd /tmp", "echo done >fertig"]
    basis = os.environ.get("C2AS_ARBEIT") or str(tmp_path)
    r = hdrun.lauf(os.path.join(basis, ziel), dat, bef, ["cc.log", "ld.log", "self.log", "asn", "fertig"], kernel=kern,
                   ausfuehrbar=ausf, em=em, frist=60_000_000_000)
    assert r["fertig"] == b"done\n"
    assert (r["cc.log"], r["ld.log"]) == (b"", b"")         # no "out of space"
    assert r["asn"] == pathlib.Path(as_host[0]).read_bytes()
    assert r["self.log"].decode() == "".join("same %s\n" % x for x in MODULE)
