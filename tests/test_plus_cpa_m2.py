"""Plan 61 M2 / plan 71 C3, the U880 side of EM1024: EM_BUS drives all 16 (4 MB: 64) segments, mutoscpa tells the kernel
how many (mc_nseg, at most 16) and the size of the card in MB (mc_nmb).

Host: MC_NSEG, MC_NMB of mutoscpa.mac == mc_nseg, mc_nmb of kernel/h/m8kc.h, segments do not overlap.
Guest (`gast`, needs K1520_PLUS_KERNEL):
  (a) table at EB80: +28H = 4 on em256, 16 on em1024; +2AH = 0 / 1 / 4 (4 MB); the latch B0H is 0 when the kernel starts;
  (b) the debugger redirects single disk requests (mb_seg in the message copy of mutoscpa) to segments 5, 15, 9, 12 (1 MB)
      and 21, 63, 16, 42 (4 MB); the data of floppy (unit 1) and GIDE disk (unit 4) reads arrives there, writes take their
      data from there; counter check: EM_SEG without MA20/MA21 (patched in memory) delivers to segment n AND 15 instead;
  (c) segment 64 is fatal ('S'), on every board.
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
VIER = "em1024+mapper+4m"             # 4 MB card (plan 71)
MASKE_MA = 8                          # offset in EM_SEG of the operand of AND 18H (segment bits 4/5 -> latch)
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
    assert any("MC_NMB" in t for t in build.pruefe_speicherangabe(dict(marken, MC_NMB=0xEBA8)))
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
@pytest.mark.parametrize("em,nseg,nmb", [("em256", 4, 0), ("em1024", 16, 1), ("em1024+mapper", 16, 1), (VIER, 16, 4)])
def test_tabelle_zeigt_segmente(tmp_path, monkeypatch, em, nseg, nmb):
    _need()
    arbeit = str(tmp_path)
    _, log = _boot(arbeit, monkeypatch, em, ["echo x >/tmp/x"], {"a": b"a\n"},
                   lambda z, m: _am_kernelstart(z, m, arbeit))
    tab = open(os.path.join(arbeit, "tab.bin"), "rb").read()
    assert tab[:4] == b"M8KC" and int.from_bytes(tab[0x28:0x2A], "big") == nseg, tab[:48].hex(" ")
    assert int.from_bytes(tab[0x2A:0x2C], "big") == nmb, tab[:48].hex(" ")
    assert not any(tab[0x2C:])
    if em != "em256":
        assert "SG3P:SG2P=0 " in log, "latch B0H not 0 at the start of the kernel"
    if em == VIER:
        assert "(B0H Bit 4:3) = 0 " in log, "latch B0H bits 3/4 not 0 at the start of the kernel"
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


# (command, redirection (unit, direction, block, index of the segment) or None)
FOLGE = [
    ("./mknod /tmp/h c 13 4", None),                                           # raw GIDE unit (floppy root: no node)
    ("./dd if=m of=/dev/rrk1 bs=512 seek=400 count=1", None),
    ("./dd if=m of=/tmp/h bs=512 seek=100 count=1", None),
    ("./dd if=/dev/rrk1 of=/tmp/a bs=512 skip=400 count=1", (1, 0, 400, 0)),        # floppy read into segment 0 of the tuple
    ("./dd if=/tmp/h of=/tmp/b bs=512 skip=100 count=1", (4, 0, 100, 1)),        # GIDE read into segment 1
    ("./dd if=m of=/dev/rrk1 bs=512 seek=401 count=1", (1, 1, 401, 2)),             # floppy write from segment 2
    ("./dd if=m of=/tmp/h bs=512 seek=101 count=1", (4, 1, 101, 3)),             # GIDE write from segment 3
    ("./dd if=/dev/rrk1 of=/tmp/c bs=512 skip=401 count=1", None),
    ("./dd if=/tmp/h of=/tmp/d bs=512 skip=101 count=1", None),
    ("./dd if=/tmp/h of=/tmp/e bs=512 skip=100 count=1", None),                  # control: the unredirected read
]
HOCH_1MB = (5, 15, 9, 12)
HOCH_4MB = (21, 63, 16, 42)       # only MA20, both, lowest of the second MB, only MA21; n AND 15 = 5, 15, 0, 10


def _auftraege(arbeit, monkeypatch, em, segmente, ohne_ma=False):
    """Run FOLGE with the four redirections to `segmente`; -> (files a..e, log, {segment: 64 KB after the run}).
    ohne_ma: EM_SEG loses its MA20/MA21 bits (patched after the start: the size probe has run unchanged)."""
    null = os.path.join(arbeit, "null.bin")
    quelle = os.path.join(arbeit, "quelle.bin")
    os.makedirs(arbeit, exist_ok=True)
    open(null, "wb").write(bytes(65536))
    open(quelle, "wb").write(QUELLE * 128)
    lesen, schreiben = segmente[:2], segmente[2:]
    sichern = sorted(set(lesen) | ({s & 15 for s in lesen} if ohne_ma else set()))

    def aendern(z, marken):
        erstes = next(i for i, ln in enumerate(z) if ln.startswith("keys ") and ln.endswith("cat\\sfertig1\\r"))
        z[erstes:erstes] = ["load %s em:%05X" % (null, s << 16) for s in sichern] + \
                           ["load %s em:%05X" % (quelle, s << 16) for s in schreiben] + \
                           (["e 0x%04X 00" % (marken["EM_SEG"] + MASKE_MA)] if ohne_ma else [])
        for nr, (_, um) in enumerate(FOLGE, 1):
            if um:
                _auftrag(z, marken, nr, *um[:3], segmente[um[3]])
        assert z[-1] == "q"
        z[-1:] = ["save %s/seg%d.bin em:%05X 65536" % (arbeit, s, s << 16) for s in sichern] + ["q"]
        return z

    alt = cpa_lauf.lauf
    monkeypatch.setattr(cpa_lauf, "lauf", lambda a, d, b, r, **k: alt(a, d, b, list("abcde"), **k))
    erg, log = _boot(arbeit, monkeypatch, em, [b for b, _ in FOLGE], {"m": MUSTER}, aendern)
    # every redirection really stopped at its request: the message copy shows class 0, the unit, direction and block
    treffer = re.findall(r"^\s*A5A8:\s+00 (0[14]) (0[01]) (?:[0-9A-F]{2} ){9}([0-9A-F]{2}) ([0-9A-F]{2})", log, re.M)
    assert [(int(u, 16), int(r, 16), int(h + l, 16)) for u, r, h, l in treffer] == [um[:3] for _, um in FOLGE if um], treffer
    return erg, log, {s: open(os.path.join(arbeit, "seg%d.bin" % s), "rb").read() for s in sichern}


@gast
@pytest.mark.parametrize("em,segmente", [("em1024", HOCH_1MB), (VIER, HOCH_4MB)], ids=["1mb", "4mb"])
def test_auftraege_in_hohe_segmente(tmp_path, monkeypatch, em, segmente):
    _need()
    erg, _, seg = _auftraege(str(tmp_path), monkeypatch, em, segmente)
    assert seg[segmente[0]].count(MUSTER) == 1, "floppy read: the block did not arrive in segment %d" % segmente[0]
    assert seg[segmente[1]].count(MUSTER) == 1, "GIDE read: the block did not arrive in segment %d" % segmente[1]
    for name in ("c", "d"):      # the written block came from segment 2 / 3 of the tuple: a 512 byte window of the pattern
        assert erg[name] and len(erg[name]) == 512 and erg[name] in QUELLE * 2, (name, erg[name] and erg[name][:16])
    assert erg["e"] == MUSTER


@gast
def test_gegenprobe_ohne_ma_bits(tmp_path, monkeypatch):
    """The 4 MB case above with EM_SEG as before plan 71 (no MA20/MA21): the transfers land in segment n AND 15."""
    _need()
    erg, _, seg = _auftraege(str(tmp_path), monkeypatch, VIER, HOCH_4MB, ohne_ma=True)
    for s in HOCH_4MB[:2]:
        assert seg[s].count(MUSTER) == 0 and seg[s & 15].count(MUSTER) == 1, s
    for name in ("c", "d"):
        assert not erg[name] or erg[name] not in QUELLE * 2, name


@gast
@pytest.mark.parametrize("em", ["em256", "em1024", VIER])
def test_segment_64_ist_fatal(tmp_path, monkeypatch, em):
    _need()
    arbeit = str(tmp_path)

    def aendern(z, marken):
        _auftrag(z, marken, 3, 4, 0, 100, 64)
        i = z.index("bd 0x%04X" % marken["IA_KOPIE"])
        return z[:i + 1] + ["g 100000000", "screen", "q"]

    _, log = _boot(arbeit, monkeypatch, em,
                   ["./mknod /tmp/h c 13 4", "sync", "./dd if=/tmp/h of=/tmp/b bs=512 skip=100 count=1"], {"m": MUSTER},
                   aendern)
    assert "mutoscpa: fatal error S" in cpa.schirm(log), cpa.schirm(log)
