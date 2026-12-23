"""Plan 61 M2, the U880 side of EM1024: EM_BUS drives all 16 segments, mutoscpa tells the kernel how many (mc_nseg).

Host: MC_NSEG of mutoscpa.mac == mc_nseg of kernel/h/m8kc.h, segments do not overlap.
Guest (`gast`, needs K1520_PLUS_KERNEL):
  (a) table at EB80 +28H shows 4 on em256 and 16 on em1024 when the kernel starts, the latch B0H is 0 then;
  (b) em1024: the debugger redirects single disk requests (mb_seg in the message copy of mutoscpa) to segments 5, 15, 9, 12;
      the data of floppy (unit 1) and GIDE disk (unit 4) reads arrives there, writes take their data from there;
  (c) segment 16 is fatal ('S'), on both boards.
"""
import os
import re
import sys

import pytest

import pfade
from test_plus_cpa_lader import _need
from test_plus_gide import hd_com

sys.path.insert(0, pfade.ort("mutos_io", "cpa", system="plus"))
import build  # noqa: E402  (mutos-plus/mutos_io/build.py)
import cpa  # noqa: E402
import cpa_disk  # noqa: E402  (tools/plus)
import cpa_lauf  # noqa: E402

gast = pytest.mark.gast
TAB = 0xEB80
NSEG = TAB + 0x28
V_NACHR = 0xA5A8                     # message copy of mutoscpa: +0 class, +1 unit, +2 direction, +5 segment, +0CH block (low word of the long)
MUSTER = bytes((i * 11 + 5 + (i >> 8) * 3) % 251 for i in range(512))      # written to the disks by the guest
QUELLE = bytes((i * 13 + 7 + (i >> 8) * 5) % 253 for i in range(512))      # lies in segments 9 and 12 (64 KB of it)


def test_speicherangabe():
    cpm = cpa.emu.cpm_bau() if not cpa.emu.fehlt() else None
    if not cpm or not cpm.werkzeugkette_da():
        pytest.skip("CP/M tool chain missing")
    marken = build.marken()
    assert build.pruefe_speicherangabe(marken) == []
    assert any("MC_NSEG" in t for t in build.pruefe_speicherangabe(dict(marken, MC_NSEG=0xEBA6)))
    assert any("SEGB936E" in t for t in build.pruefe_speicherangabe(dict(marken, SEGB936E=0xBF41)))


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    return open(datei, "rb").read()


def _programme():
    """dd and mknod are not on the root disk: those of the MUTOS command disk, put on the source disk (run as ./dd)."""
    import tempfile
    import gastbau
    with tempfile.TemporaryDirectory(prefix="m2_cmd_") as t:
        aus = gastbau._cmd_programme(t, ("dd",))
        aus["mknod"] = _von_cmd(t, "etc/mknod")
    return aus


def _von_cmd(ordner, name):
    import subprocess
    import gast_as
    import gastbau
    subprocess.run([gast_as.disktool(), "get", gast_as.disk(gastbau.CMD_HFE), name, "--to", ordner], check=True,
                   capture_output=True)
    with open(os.path.join(ordner, name), "rb") as f:
        return f.read()


def _boot(arbeit, monkeypatch, em, befehle, quellen, aendern, haenger=False):
    """Guest run over CP/A with unit 4 = GIDE drive F:, the debugger script passed through `aendern(lines, marks)`."""
    os.makedirs(arbeit, exist_ok=True)
    marken = build.marken()
    alt = cpa_lauf.skript

    def skript(*a, **k):
        text, nr = alt(*a, **k)
        return "\n".join(aendern(text.splitlines(), marken)) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "skript", skript)
    boot = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=hd_com((5, None, None, None)))
    aus = {}
    quellen = dict(quellen, **_programme())
    erg = cpa_lauf.lauf(os.path.join(arbeit, "lauf"), [quellen], befehle, [], boot_hfe=boot, ausgabe=aus, em=em,
                        frist=3_000_000_000, haenger=haenger, schirm=True, ausfuehrbar=["dd", "mknod"])
    return erg, open(aus["log"], errors="replace").read()


def _am_kernelstart(z, marken, arbeit):
    """Halt at the first pass of HAUPT (the kernel has just been released): table record and latch."""
    i = z.index("keys r")
    z[i:i] = ["b 0x%04X" % marken["HAUPT"]]
    z[i + 2:i + 2] = ["g 2000000000", "save %s/tab.bin em:EB80 128" % arbeit, "dev em", "bd 0x%04X" % marken["HAUPT"]]
    return z


@gast
@pytest.mark.parametrize("em,nseg", [("em256", 4), ("em1024", 16)])
def test_tabelle_zeigt_segmente(tmp_path, monkeypatch, em, nseg):
    _need()
    arbeit = str(tmp_path)
    _, log = _boot(arbeit, monkeypatch, em, ["echo x >/tmp/x"], {"a": b"a\n"},
                   lambda z, m: _am_kernelstart(z, m, arbeit))
    tab = open(os.path.join(arbeit, "tab.bin"), "rb").read()
    assert tab[:4] == b"M8KC" and int.from_bytes(tab[0x28:0x2A], "big") == nseg, tab[:48].hex(" ")
    assert not any(tab[0x2A:])
    if em == "em1024":
        assert "SG3P:SG2P=0 " in log, "latch B0H not 0 at the start of the kernel"
    assert "ENDES" in log


def _auftrag(z, marken, befehl_nr, einheit, richtung, block, seg):
    """Redirect the disk request (unit, direction, block) of command number befehl_nr to segment seg."""
    ziel = [i for i, ln in enumerate(z) if ln.startswith("keys ") and ln.endswith("cat\\sfertig%d\\r" % befehl_nr)]
    assert len(ziel) == 1
    i = ziel[0]
    # the expression evaluator of k1520dbg has no && (such a condition is never true): one OR of XORs, == 0
    werte = ((V_NACHR, 0), (V_NACHR + 1, einheit), (V_NACHR + 2, richtung), (V_NACHR + 12, block >> 8),
             (V_NACHR + 13, block & 255))
    bp = "b 0x%04X if (%s)==0" % (marken["IA_KOPIE"], "|".join("([0x%04X]^%d)" % p for p in werte))
    z[i + 1:i + 1] = ["g 3000000000", "d 0x%04X 14" % V_NACHR, "e 0x%04X %02X" % (V_NACHR + 5, seg),
                      "bd 0x%04X" % marken["IA_KOPIE"]]
    z[i:i] = [bp]


# (command, redirection (unit, direction, block, segment) or None)
FOLGE = [
    ("./mknod /tmp/h c 13 4", None),                                           # raw GIDE unit (floppy root: no node)
    ("./dd if=m of=/dev/rrk1 bs=512 seek=400 count=1", None),
    ("./dd if=m of=/tmp/h bs=512 seek=100 count=1", None),
    ("./dd if=/dev/rrk1 of=/tmp/a bs=512 skip=400 count=1", (1, 0, 400, 5)),        # floppy read into segment 5
    ("./dd if=/tmp/h of=/tmp/b bs=512 skip=100 count=1", (4, 0, 100, 15)),       # GIDE read into segment 15
    ("./dd if=m of=/dev/rrk1 bs=512 seek=401 count=1", (1, 1, 401, 9)),             # floppy write from segment 9
    ("./dd if=m of=/tmp/h bs=512 seek=101 count=1", (4, 1, 101, 12)),            # GIDE write from segment 12
    ("./dd if=/dev/rrk1 of=/tmp/c bs=512 skip=401 count=1", None),
    ("./dd if=/tmp/h of=/tmp/d bs=512 skip=101 count=1", None),
    ("./dd if=/tmp/h of=/tmp/e bs=512 skip=100 count=1", None),                  # control: the unredirected read
]


@gast
def test_auftraege_in_hohe_segmente(tmp_path, monkeypatch):
    _need()
    arbeit = str(tmp_path)
    null = os.path.join(arbeit, "null.bin")
    quelle = os.path.join(arbeit, "quelle.bin")
    os.makedirs(arbeit, exist_ok=True)
    open(null, "wb").write(bytes(65536))
    open(quelle, "wb").write(QUELLE * 128)

    def aendern(z, marken):
        erstes = next(i for i, ln in enumerate(z) if ln.startswith("keys ") and ln.endswith("cat\\sfertig1\\r"))
        z[erstes:erstes] = ["load %s em:%05X" % (null, s << 16) for s in (5, 15)] + \
                           ["load %s em:%05X" % (quelle, s << 16) for s in (9, 12)]
        for nr, (_, um) in enumerate(FOLGE, 1):
            if um:
                _auftrag(z, marken, nr, *um)
        assert z[-1] == "q"
        z[-1:] = ["save %s/seg%d.bin em:%05X 65536" % (arbeit, s, s << 16) for s in (5, 15)] + ["q"]
        return z

    erg = {}

    def lauf_mit_rueck():
        alt = cpa_lauf.lauf
        monkeypatch.setattr(cpa_lauf, "lauf", lambda a, d, b, r, **k: alt(a, d, b, list("abcde"), **k))
        return _boot(arbeit, monkeypatch, "em1024", [b for b, _ in FOLGE], {"m": MUSTER}, aendern)

    erg, log = lauf_mit_rueck()
    # every redirection really stopped at its request: the message copy shows class 0, the unit, direction and block
    treffer = re.findall(r"^\s*A5A8:\s+00 (0[14]) (0[01]) (?:[0-9A-F]{2} ){9}([0-9A-F]{2}) ([0-9A-F]{2})", log, re.M)
    assert [(int(u, 16), int(r, 16), int(h + l, 16)) for u, r, h, l in treffer] == [um[:3] for _, um in FOLGE if um], treffer
    seg = {s: open(os.path.join(arbeit, "seg%d.bin" % s), "rb").read() for s in (5, 15)}
    assert seg[5].count(MUSTER) == 1, "floppy read: the block did not arrive in segment 5"
    assert seg[15].count(MUSTER) == 1, "GIDE read: the block did not arrive in segment 15"
    for name in ("c", "d"):      # the written block came from segment 9 / 12: a 512 byte window of the pattern
        assert erg[name] and len(erg[name]) == 512 and erg[name] in QUELLE * 2, (name, erg[name] and erg[name][:16])
    assert erg["e"] == MUSTER


@gast
@pytest.mark.parametrize("em", ["em256", "em1024"])
def test_segment_16_ist_fatal(tmp_path, monkeypatch, em):
    _need()
    arbeit = str(tmp_path)

    def aendern(z, marken):
        _auftrag(z, marken, 3, 4, 0, 100, 16)
        i = z.index("bd 0x%04X" % marken["IA_KOPIE"])
        return z[:i + 1] + ["g 100000000", "screen", "q"]

    _, log = _boot(arbeit, monkeypatch, em,
                   ["./mknod /tmp/h c 13 4", "sync", "./dd if=/tmp/h of=/tmp/b bs=512 skip=100 count=1"], {"m": MUSTER},
                   aendern)
    assert "mutoscpa: fatal error S" in cpa.schirm(log), cpa.schirm(log)
