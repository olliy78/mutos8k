"""Guard for plan 54a K6.6 (disk types since plan 54c K9.2): type choice in M8KCFG and the kernel check of M8KBOOT
(since plan 54c K9.3 the identification string of the kernel at 023EH, capability digit >= 1; type 3 = the former format 1, type 1 = the former
format 0).

Guest (`gast`):
 (a) type 3 on unit 3 with the original kernel: message, warm boot to A>, the U8001 is never released (`M8KBOOT` and
     `M8KBOOT K`);
 (c) type 1 boots the original and the new kernel (the full boot with work tests: test_plus_cpa_k5.py);
 (d) synthetic kernel files: the identification string at the fixed address is read (digit, NUL within 24 bytes), anything else is
     refused (wrong place, old marker, no digit, no NUL);
 (b)+(e) with K1520_PLUS_KERNEL: type 3 for unit 3 TYPED into M8KCFG (unit 2, the root: test_plus_cpa_k65.py), saved, `M8KBOOT`, mount of a
     720K disk, a file behind block 608 is read.
K66_ARBEIT=<dir> keeps the work files of (b)+(e) there.
"""
import os
import re

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import _kern
from test_plus_cpa_k63 import _disktool, parse
from test_plus_cpa_lader import (HDFRAGEN, WURZELFRAGE, KENN_ADR, LINIEN, UHRFRAGE, kennung, _block, _com, _com_von, _kernel, _lauf, _mit_block, _need, _neu_summe,
                                 _release_adr, cpa)

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import gastlauf  # noqa: E402  (tools/plus)

gast = pytest.mark.gast
MELDUNG = "M8KBOOT: KERNEL CANNOT USE THIS FORMAT"
ZU_NEU = "M8KBOOT: KERNEL TOO NEW"
# prefix there but no usable digit: refused by the version check before the disk types are looked at
UNBRAUCHBAR = ("ziffer_0", "ziffer_kein", "ohne_nul")
TYP3 = ((1, 1, 1, 3), (0xFF,) * 4)


def _reset16(arbeit):
    with open(os.path.join(arbeit, "em.log")) as f:
        em = f.read().splitlines()
    assert any("OUT PIO B-Daten=38" in ln for ln in em), "EM log is empty"
    return [ln.split()[3] for ln in em if ln.split()[2:3] == ["RESET16"]]


# ------------------------------------------------------------------------------------------ fast

def test_kennung_einmal_im_lader():
    """M8KBOOT.COM holds the signature 'M8KCFG' once (the patch block) and the prefix 'MUTOS-PLUS ' once (the compare text of GETID, in
    front of the patch block); the old marker strings are gone."""
    com = _com()
    assert com.count(b"M8KCFG") == 1
    assert com.count(b"MUTOS-PLUS ") == 1 and com.index(b"MUTOS-PLUS ") < 0x80
    assert b"M8KCFG1" not in com and bytes(255 - c for c in b"M8KCFG1") not in com


# -------------------------------------------------------------------------- (a) original kernel

@gast
@pytest.mark.parametrize("aufruf", ["M8KBOOT", "M8KBOOT\\sK"], ids=["voll", "K"])
def test_a_original_kernel_format1(tmp_path, aufruf):
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    assert kern[KENN_ADR:KENN_ADR + 11] != b"MUTOS-PLUS "
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(*TYP3), "MUTOS.SYS": kern},
                ["emlog %s/em.log" % arbeit, "b 0x9000", "b 0x%04X" % _release_adr(), "keys %s\\r" % aufruf,
                 'gscreen "THIS FORMAT" 600000000', "g 60000000", "screen", "emlog off"])
    t = cpa.schirm(log)
    assert MELDUNG in t and "KERNEL LOADED" not in t, t
    assert re.search(r"A>\.?$", t.rstrip()), ("warm boot back to the prompt", t)
    assert not re.search(r"\*\* bp", log), "neither the image nor the release of the U8001 may be reached"
    # the only RESET16 0 is the instant in EMINIT between switching PIO port B to bit mode and writing its output register
    # (STOP16 set; unchanged since plan 48 C2.3); the release OUT (0A9H),2CH never happens
    assert _reset16(arbeit) == ["0", "1"], "the U8001 was released"
    with open(os.path.join(arbeit, "em.log")) as f:
        assert "OUT PIO B-Daten=2C" not in f.read()


# -------------------------------------------------------------------------- (c) type 1

@gast
@pytest.mark.parametrize("welcher", ["original", "plus"])
def test_c_format0_beide_kernel(tmp_path, welcher):
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit) if welcher == "original" else _kern()
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern},
                ["emlog %s/em.log" % arbeit, "keys M8KBOOT\\r", "b 0x9000", "g 80000000",
                 "save %s/em0.bin em:0 %d" % (arbeit, len(kern)), "screen", "emlog off"])
    assert re.search(r"bp.*PC=9000", log), cpa.schirm(log)
    with open(os.path.join(arbeit, "em0.bin"), "rb") as f:
        assert f.read() == kern


# -------------------------------------------------------------------------- (d) synthetic kernels

STUECK = 4096


def _datei(muster, ab, laenge=3 * STUECK):
    """Kernel file of `laenge` bytes (filler 55H) with `muster` at offset `ab`."""
    d = bytearray(b"\x55" * laenge)
    d[ab:ab + len(muster)] = muster
    assert len(d) == laenge
    return bytes(d)


# the identification string is there: the loader goes on to the release of the U8001 (unit 3 has type 3: capability >= 1)
GEFUNDEN = {
    "kap1": _datei(kennung(1), KENN_ADR),
    "kap2": _datei(kennung(2), KENN_ADR),
    "kap4": _datei(kennung(4), KENN_ADR),
    "version_lang": _datei(kennung(2, b"1234567.89"), KENN_ADR),      # 23 characters + NUL: the whole field
    "ohne_polster": _datei(b"MUTOS-PLUS 1.0 2\0", KENN_ADR),         # the rest of the field is filler, not NUL
}
# no usable string: refused (type 3 on unit 3 needs capability 1)
FEHLT = {
    "alte_marke_hinten": _datei(b"M8KCFG1\0", STUECK - 4),
    "alte_marke_am_platz": _datei(b"M8KCFG1\0", KENN_ADR),
    "falsche_stelle": _datei(kennung(2), KENN_ADR + 2),
    "zweites_stueck": _datei(kennung(2), STUECK + KENN_ADR),
    "ziffer_0": _datei(kennung(0), KENN_ADR),
    "ziffer_kein": _datei(b"MUTOS-PLUS 1.0 x\0", KENN_ADR),
    "ohne_nul": _datei(kennung(2)[:16] + b"x" * 8, KENN_ADR),      # 24 characters, no NUL within the field
    "anderer_name": _datei(b"MUTOS-PLIS 1.0 2\0", KENN_ADR),
    "ohne_leerzeichen": _datei(b"MUTOS-PLUS1.0 2\0", KENN_ADR),
}


@gast
@pytest.mark.parametrize("fall", sorted(GEFUNDEN))
def test_d_marke_gefunden(tmp_path, fall):
    _need()
    arbeit = str(tmp_path)
    kern = GEFUNDEN[fall]
    assert kern[KENN_ADR:KENN_ADR + 11] == b"MUTOS-PLUS "
    halt = _release_adr()
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(*TYP3), "MUTOS.SYS": kern},
                ["keys M8KBOOT\\sK\\r", "b 0x%04X" % halt, "g 80000000", "screen"])
    assert re.search(r"bp.*PC=%04X" % halt, log, re.I), cpa.schirm(log)


@gast
def test_d_teiltreffer_abgelehnt(tmp_path):
    """All cases in one CP/A session: P<n>.COM loads K<n>.SYS; each one has to come back with the message."""
    _need()
    arbeit = str(tmp_path)
    dateien, zeilen = {}, ["b 0x%04X" % _release_adr(), "b 0x9000"]
    namen = sorted(FEHLT)
    for n, fall in enumerate(namen):
        assert FEHLT[fall][KENN_ADR:KENN_ADR + 24] != kennung(2)[:24] or fall == "zweites_stueck"

        def a(b, n=n):
            b[8:19] = b"K%d      SYS" % n
            _neu_summe(b)
        dateien["P%d.COM" % n] = _mit_block(_konfig(*TYP3), a)
        dateien["K%d.SYS" % n] = FEHLT[fall]
        zeilen += ["keys P%d\\sK\\r" % n, "g 100000000", "screen"]
    log = _lauf(arbeit, dateien, zeilen)
    assert not re.search(r"\*\* bp", log), "a file without the marker was accepted"
    schirme = cpa.schirme(log)
    assert len(schirme) == len(namen)
    for n, (fall, s) in enumerate(zip(namen, schirme)):
        t = "\n".join(s).rstrip()
        nach = t[t.rfind("A>P%d K" % n):]
        meldung = ZU_NEU if fall in UNBRAUCHBAR else MELDUNG
        assert "A>P%d K" % n in t and meldung in nach and re.search(r"A>\.?$", nach), (fall, t)


# -------------------------------------------------------------------------- (b) + (e) whole way

def _platte(arbeit):
    """720K disk: `fill` takes the blocks up to 719, `hoch` lies behind it."""
    q = os.path.join(arbeit, "q_w")
    os.makedirs(q, exist_ok=True)
    text = b"".join(b"high block line %04d\n" % i for i in range(150))
    for n, d in (("fill", bytes(660 * 512)), ("hoch", text)):
        with open(os.path.join(q, n), "wb") as f:
            f.write(d)
    pfad = os.path.join(arbeit, "w9.img")
    if os.path.exists(pfad):
        os.remove(pfad)
    _disktool("create", pfad, "--fs", "wega_ds80_9x512", "--blocks", "1440")
    for n in ("fill", "hoch"):
        _disktool("put", pfad, os.path.join(q, n))
    with open(pfad, "rb") as f:
        bloecke = parse(f.read())[0]["hoch"][1]
    assert min(bloecke) > 608, bloecke
    return pfad, text, bloecke


def _tippen():
    """M8KCFG dialog: everything kept, except type 3 for unit 3."""
    z = ["keys M8KCFG\\r", 'gscreen "Kernel file name" 300000000', "g 3000000"]

    def schritt(antwort, warte):
        z.extend(["keys " + antwort + "\\r", 'gscreen "%s" 300000000' % warte, "g 6000000"])
    for w in ("Load drive", "Unit 0 drive", "Unit 1 drive", "Unit 2 drive", "Unit 3 drive", "Unit 0 type",
              "Unit 1 type", "Unit 2 type"):
        schritt("", w)
    schritt("", "Unit 3 type")            # unit 2 (root): Return keeps 1
    schritt("4", "Invalid type")
    schritt("0", "Invalid type")          # plan 54c: there is no type 0
    schritt("3", HDFRAGEN[0])
    for w in HDFRAGEN[1:] + [WURZELFRAGE, "Autostart"]:     # plan 51: the hard disk units
        schritt("", w)
    z.append("screen")
    schritt("", LINIEN[0])
    for w in LINIEN[1:] + [UHRFRAGE, "Save? (Y/N)"]:
        schritt("", w)
    z += ["screen", "keys Y", 'gscreen "M8KCFG: SAVED" 300000000', "g 6000000"]
    return z


@gast
def test_e_getippt_und_gemountet(tmp_path, monkeypatch):
    _need()
    kern = _kern()
    arbeit = os.environ.get("K66_ARBEIT") or str(tmp_path)
    os.makedirs(arbeit, exist_ok=True)
    platte, text, bloecke = _platte(arbeit)
    orig_disks, orig_skript = cpa_lauf._disks, cpa_lauf.skript

    def vorspann(a):
        z = ['gscreen "A>" 300000000'] + _tippen() + ["keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in (("A", "tmp"), ("B", "usr"), ("C", "root")):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        z += ["eject D", "mount D %s ds80_9x512" % platte]
        return z + ["keys r", 'gscreen "login:" 600000000', "g 3000000"]

    def disks(a, disketten, befehle, ausfuehrbar):
        tmp = orig_disks(a, disketten, befehle, ausfuehrbar)
        q = os.path.join(a, "qk")
        os.makedirs(q, exist_ok=True)
        for i in range(1, len(befehle) + 1):
            with open(os.path.join(q, "fertig%d" % i), "w") as f:
                f.write("END%d\n" % i)
        gastlauf._put(tmp, [os.path.join(q, "fertig%d" % i) for i in range(1, len(befehle) + 1)])
        return tmp

    def skript(a, disketten, befehle, frist, schirm=False):
        t, nr = orig_skript(a, disketten, befehle, frist, schirm)
        z = t.splitlines()
        z.remove("keys /etc/mount\\s/dev/rk3\\s/mnt\\r")        # mounted by the commands below
        z[z.index("keys cd\\s/mnt\\r")] = "keys cd\\s/tmp\\r"
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    monkeypatch.setattr(cpa_lauf, "_disks", disks)
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    boot = cpa_disk.bootdiskette(arbeit, kernel=kern)           # the checked-in M8KBOOT.COM, default patch block
    lauf_dir = os.path.join(arbeit, "boot")
    info = {}
    erg = cpa_lauf.lauf(lauf_dir, [], ["/etc/mount /dev/rk3 /mnt >r0 2>&1", "cat /mnt/hoch >r1",
                                       "ls -l /mnt >r2", "/etc/umount /dev/rk3 >r3 2>&1"],
                        ["r0", "r1", "r2", "r3"], boot_hfe=boot, schirm=True, frist=1_500_000_000, wanduhr=900,
                        ausgabe=info)
    with open(info["log"], errors="replace") as f:
        log = f.read()
    print("run %.0f s; mount %r; ls %r" % (info["dauer"], erg["r0"], erg["r2"]))
    print("hoch: %d bytes, disk blocks %d..%d" % (len(erg["r1"] or b""), min(bloecke), max(bloecke)))
    alles = cpa._alles(log)
    assert "capability 2" not in alles, "the root note belongs to unit 2 only"
    for s in ("Invalid type (use 1, 2 or 3)",
              "Unit 3 type (1 = 26x128, 2 = 8x512, 3 = WEGA 9x512 720K) [1]: 3", "capability 1",
              "Unit 2 drive  : *  type: 1", "Unit 3 drive  : *  type: 3"):
        assert s in alles, (s, alles)
    com = _com_von(arbeit, os.path.join(lauf_dir, "boot4.hfe"))
    i = _block(com)
    assert list(com[i + 36:i + 40]) == [1, 1, 1, 3] and sum(com[i:i + 128]) % 256 == 0, com[i:i + 48].hex(" ")
    assert erg["r1"] == text, erg
    assert b"fill" in erg["r2"] and b"hoch" in erg["r2"]
