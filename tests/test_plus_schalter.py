"""Plan 65 L1: kernel switches FDDRV, NLP, NTTY (kernel/h/param.h).

Host tests: the switches have the values the plan asks for (plus build all off, original and "on" build the old scope), abs.s and bss.s are the product of the
switches (tools/plus/seg0karte.py), the C sources are unchanged without -DPLUSCFG and, with the switches on, unchanged against the state before plan 65
(preprocessor output, whitespace normalised, recorded from the files before the change), a switched-off device has `nodev` rows.
Guest test (gast, K1520_PLUS_KERNEL = a plus kernel with the switches off): opening /dev nodes of the switched-off devices fails at once.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import hashlib
import os
import re
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import seg0karte  # noqa: E402

gast = pytest.mark.gast
PLUS = pfade.pfad("kernel", "plus")

# sha256 (first 16 hex digits) of `cpp -P -undef -Ikernel/h -Ikernel/c [-DPLUSCFG] FILE` with all white space squeezed, recorded from the files of
# commit 4d2a3e9 (before plan 65 L1).  "orig" = without -DPLUSCFG, "plus" = with it.  daten.c is a plus-only file.
GRUNDLINIE = {
    ("kernel/c/lp.c", "orig"): "6ea1579510ea1671", ("kernel/c/lp.c", "plus"): "ef362c2906a89389",
    ("kernel/c/tty.c", "orig"): "bf1523a9dace6711", ("kernel/c/tty.c", "plus"): "a5fc25e08d3a03ef",   # plan 70 P1: PUTWAIT in putchar() (before: c8090a296e18533c; plan 65 L4: block delivery, before bf1523a9dace6711)
    ("kernel/c/dev0.c", "orig"): "e698ebe8caee26e7", ("kernel/c/dev0.c", "plus"): "4f6d4f4eb03a3ef2",
    ("kernel/conf/conf.c", "orig"): "a8e66c77e336ef06", ("kernel/conf/conf.c", "plus"): "ea40fc136d59e078",
    ("kernel/plus/daten.c", "plus"): "0be361a26a141aa0",
}
AN_FLAGS = ["-DPLUSCFG", "-DFDDRV", "-DNLP=2", "-DNTTY=4"]


def _cpp(datei, flags=()):
    """Preprocessor output of a kernel source; skips the test when no cpp is installed."""
    if not shutil.which("cpp"):
        pytest.skip("cpp missing")
    r = subprocess.run(["cpp", "-P", "-undef", "-I%s" % (pfade.pfad("kernel", "h")), "-I%s" % (pfade.pfad("kernel", "c")), *flags, str(pfade.pfad(datei))],
                       capture_output=True, text=True)
    return r.stdout


def _hash(text):
    return hashlib.sha256(re.sub(r"\s+", " ", text).strip().encode()).hexdigest()[:16]


def _norm_hash(datei, flags):
    return _hash(_cpp(datei, flags))


def test_schalter_wie_der_plan_will():
    """Plus build: FDDRV off, NLP 1, NTTY 3; original (no PLUSCFG): FDDRV, NLP 2, NTTY 4."""
    assert seg0karte.schalter() == {"ntty": 3, "nlp": 1, "fddrv": False}
    text = (pfade.pfad("kernel", "h", "param.h")).read_text(encoding="latin-1")
    orig = re.search(r"#else\n(.*?)#endif", text[text.index("#ifdef PLUSCFG"):], re.S).group(1)
    assert "#define\tFDDRV" in orig and re.search(r"#define\tNLP\t2", orig) and re.search(r"#define\tNTTY\t4", orig)


def test_abs_und_bss_sind_das_erzeugnis_der_schalter():
    """The checked-in abs.s and bss.s are exactly what seg0karte makes from the switches; with all switches on the layout is that of plan 61 M0b."""
    c = seg0karte.schalter()
    assert (PLUS / "abs.s").read_text() == seg0karte.abs_s_erzeugen(c)
    assert (PLUS / "bss.s").read_text() == seg0karte.bss_s_fuer(c)
    assert re.search(r"^G\t_ttyt\tA\[%B4 B\]$", (PLUS / "bss.s").read_text(), re.M)          # 3 lines x 60 bytes
    an = {n: a for n, a, _ in seg0karte.layout(seg0karte.AN)}
    assert an == {"_cfreeli": 0xE536, "_ttyhw": 0xE53A, "_ttyobuf": 0xE572, "_lpt": 0xE6B2, "_lpbuf": 0xE6E6, "_lpmbx": 0xE7E6, "_rkmbox": 0xE802,
                  "_fdbuf": 0xE810, "_fdmbx": 0xE828, "_fdu": 0xE836, "_nofault": 0xE846, "_nofhdl": 0xE848, "_fpcell": 0xE84A, "_mapq": 0xE84C,
                  "_mapbusy": 0xE854, "_absend": 0xE856}
    assert re.search(r"A\[%F0 B\]", seg0karte.bss_s_fuer(seg0karte.AN))                     # 4 lines x 60 bytes, as before


def test_ersparnis_des_blocks():
    """The off layout starts higher by the size of the switched-off parts: dev0 54, printer slot 168, line 94 bytes = 316 bytes; the block stays below EB80."""
    aus, an = seg0karte.block_start(seg0karte.schalter()), seg0karte.block_start(seg0karte.AN)
    assert aus - an == 54 + (26 + 128 + 14) + (14 + 80) == 316
    assert seg0karte.CFREE + 784 <= seg0karte.TABELLE
    for c in (seg0karte.schalter(), seg0karte.AN):
        seg0karte.karte(seg0karte.abs_s_erzeugen(c), (pfade.pfad("kernel", "c", "ureg.c")).read_text(), c)


@pytest.mark.parametrize("datei", ["kernel/c/lp.c", "kernel/c/tty.c", "kernel/c/dev0.c", "kernel/conf/conf.c"])
def test_original_ohne_pluscfg_unveraendert(datei):
    """Without -DPLUSCFG (the original build) the preprocessed sources are those of before plan 65: the round trip stays byte-identical."""
    assert _norm_hash(datei, []) == GRUNDLINIE[(datei, "orig")]


@pytest.mark.parametrize("datei", ["kernel/c/lp.c", "kernel/c/tty.c", "kernel/c/dev0.c", "kernel/conf/conf.c", "kernel/plus/daten.c"])
def test_plus_mit_schaltern_an_wie_vorher(datei):
    """With the switches on (FDDRV, NLP 2, NTTY 4) the plus sources are those of before plan 65."""
    assert _norm_hash(datei, AN_FLAGS) == GRUNDLINIE[(datei, "plus")]


def test_plus_mit_schaltern_aus_ist_anders():
    """The off build really differs: nodev rows, no dev0 body, unit limits 1 and 3."""
    dev0 = _cpp("kernel/c/dev0.c", ["-DPLUSCFG"])
    assert "fdintr" in dev0 and "fdstart" not in dev0 and "fdopen" not in dev0
    conf = _cpp("kernel/conf/conf.c", ["-DPLUSCFG"])
    assert re.search(r"bdevsw\[\]\s*=\s*\{\s*\{\s*nodev,\s*nodev,\s*nodev,\s*0\s*\}", conf)
    assert "fdopen," not in conf.split("struct bdevsw")[1].split("struct linesw")[0]
    assert re.search(r"d >= nlp \|\| d >= 1 ", _cpp("kernel/c/lp.c", ["-DPLUSCFG"]))
    assert re.search(r"if \(d >= 3\)", _cpp("kernel/c/tty.c", ["-DPLUSCFG"]))
    assert re.search(r"cf_8c94 = 3;", _cpp("kernel/plus/daten.c", ["-DPLUSCFG"]))
    dev0_an = _cpp("kernel/c/dev0.c", AN_FLAGS)
    assert "fdstart" in dev0_an and "fdopen" in dev0_an


def test_alle_schaltermodule_werden_mit_pluscfg_gebaut():
    """The switches of param.h have their plus values only under -DPLUSCFG: every module that reads NTTY/NLP/FDDRV must be compiled with it, else it
    keeps the original scope (4 lines) while bss.s and abs.s are laid out for 3 (found in the first guest run: tty3 still opened)."""
    mk = (PLUS / "Makefile").read_text() + (PLUS / "mk1").read_text() + (PLUS / "mk2").read_text()
    for modul in ("tty", "lp", "dev0", "conf", "daten"):
        regel = re.search(r"^%s\.o:.*\n\t(.*)$" % modul, mk, re.M)
        assert regel and "-DPLUSCFG" in regel.group(1).split(), modul


def test_lpt_und_ttyt_passen_zu_den_schaltern():
    """The arrays of the BSS and of the fixed block have the sizes the switches give; the kernel refuses what does not exist."""
    sizes = {n: g for n, _, g in seg0karte.layout(seg0karte.schalter())}
    assert sizes["_ttyhw"] == 14 * 3 and sizes["_ttyobuf"] == 80 * 3
    assert sizes["_lpt"] == 26 and sizes["_lpbuf"] == 128 and sizes["_lpmbx"] == 14
    assert "_fdbuf" not in sizes and "_fdmbx" not in sizes and "_fdu" not in sizes


# ---------------------------------------------------------------------------------------------------------------------------------------- guest

BEFEHLE = [
    "./mknod /tmp/fd0 b 0 0 >/tmp/m1 2>&1",
    "./mknod /tmp/rfd0 c 10 0 >/tmp/m2 2>&1",
    "./mknod /tmp/tty3 c 0 3 >/tmp/m3 2>&1",
    "./mknod /tmp/lp1 c 5 1 >/tmp/m4 2>&1",
    "./dd if=/tmp/rfd0 of=/dev/null bs=512 count=1 >/tmp/r1 2>&1",
    "./dd if=/tmp/fd0 of=/dev/null bs=512 count=1 >/tmp/r2 2>&1",
    "./dd if=/dev/null of=/tmp/tty3 count=1 >/tmp/r3 2>&1",
    "./dd if=/dev/null of=/tmp/lp1 count=1 >/tmp/r4 2>&1",
    "./dd if=/dev/null of=/dev/tty1 count=1 >/tmp/r5 2>&1",
    "./dd if=/dev/rrk0 of=/dev/null bs=512 count=1 >/tmp/r6 2>&1",
    "(cat /mnt/t.c >/dev/lp) >/tmp/r7 2>&1",
    "(cat /mnt/t.c /mnt/t.c /mnt/t.c /mnt/t.c >/dev/lp) >/tmp/r8 2>&1",
    "./pstat -t >/tmp/pt 2>&1",
    "ps >/tmp/ps 2>&1",
]
RUECK = ["m1", "m2", "m3", "m4", "r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "pt", "ps"]


@gast
def test_abgeschaltete_geraete_scheitern_sofort(tmp_path):
    """Guest (CP/A): a node of dev0 (b 0 0, c 10 0), of tty3 (c 0 3) and of printer slot 2 (c 5 1) cannot be opened (`cannot open`/`cannot create` at once, no
    `tm0:` retry, no `I/O error`), while tty1, the first printer /dev/lp, the raw disk and `ps`/`pstat` work.  Red with a kernel that has the devices: dev0 answers `read: I/O error`
    (plan 62 seg0 study 1.4) and tty3 opens.  K1520_PLUS_KERNEL: a plus kernel built with the switches off."""
    import subprocess as sp
    import cpa
    if not os.environ.get("K1520_PLUS_KERNEL"):
        pytest.skip("set K1520_PLUS_KERNEL to a plus kernel with the switches off")
    if cpa.fehlt(werkzeug=True):
        pytest.skip("emulator or tool chain missing")
    import cpa_disk
    import cpa_lauf
    import gast_as
    import gastbau
    kern = open(os.environ["K1520_PLUS_KERNEL"], "rb").read()
    arbeit = str(tmp_path)
    quellen = {"t.c": "int f(a)\nint a;\n{\n\treturn a + 1;\n}\n"}
    for n in ("dd", "mknod", "ps", "pstat"):
        d = os.path.join(arbeit, "cmdbin")
        os.makedirs(d, exist_ok=True)
        sub = "etc/" if n == "mknod" else "bin/"
        sp.run([gast_as.disktool(), "get", gast_as.disk(gastbau.CMD_HFE), sub + n, "--to", d], check=True, stdout=sp.DEVNULL)
        quellen[n] = open(os.path.join(d, sub + n), "rb").read()
    platte = cpa_disk.bootdiskette(arbeit, kernel=kern)
    erg = cpa_lauf.gast_befehle(os.path.join(arbeit, "lauf"), quellen, BEFEHLE, RUECK, boot_hfe=platte, schirm=True, ausfuehrbar=["dd", "mknod", "ps", "pstat"],
                                frist=6_000_000_000, wanduhr=1500)
    t = {n: (erg.get(n) or b"").decode("latin-1") for n in RUECK}
    for n in ("r1", "r2"):
        assert "cannot open" in t[n] and "I/O error" not in t[n], (n, t[n])
    assert "cannot" in t["r3"], t["r3"]                    # tty3: open refused (ENXIO)
    assert "cannot" in t["r4"], t["r4"]                    # printer slot 2: open refused (EIO, `d >= nlp` already today)
    assert "cannot" not in t["r5"], t["r5"]                # tty1 opens
    assert "1+0 records" in t["r6"], t["r6"]               # raw disk still works
    # the first printer stays with NLP 1 (owner 2026-12-17): the open and the writes of /dev/lp (4 x 35 bytes also fill the 128 byte slot buffer once) give no message
    assert t["r7"].strip() == "" and t["r8"].strip() == "", (t["r7"], t["r8"])
    assert "tm0:" not in open(os.path.join(arbeit, "lauf", "lauf.log"), errors="replace").read()
    assert t["ps"].strip(), "ps gave nothing"
