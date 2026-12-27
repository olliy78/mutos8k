"""Plan 70 P1: the kernel with a U8001 at 8 MHz (emulator option --em-mhz 8).

Host: the waits of the kernel that count instructions, computed from the sources, and the INT-16 pulse (the emulator does not check the
minimum pulse width, so only the calculation can prove it).  Guest (mark gast): many kernel messages while the floppy is busy; every
character has to reach the console of the U880.  Kernel: env K1520_PLUS_KERNEL (mutos_1216.plus-p8 and older lose characters).
"""
import os
import re
import sys

import pytest

import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))

HZ880 = 2457600                     # cycle counter of the debugger
MHZ = 8_000_000


def quelle(*teile):
    return pfade.pfad("kernel", *teile, system="plus").read_text(encoding="latin-1")


def konstante(text, name):
    return int(re.search(r"^#define\s+%s\s+(\d+)L" % name, text, re.M).group(1))


def test_putchar_wartet_laenger_als_der_u880_braucht():
    """Measured (p8, 8 MHz, floppy writing): the U880 answers after up to 0.8 s; the wait loop costs about 34 cycles per poll (10000 polls
    = 43 ms at 8 MHz).  Demanded: at least 3 s."""
    polls = konstante(quelle("c", "tty.c"), "PUTWAIT")
    assert polls * 34 / MHZ >= 3.0
    assert "t = PUTWAIT;" in quelle("c", "tty.c")


def test_uhr_wartet_bei_8mhz_so_lange_wie_bisher_bei_4mhz():
    assert konstante(quelle("c", "main.c"), "RTCWAIT") >= 2 * 600000


def test_int16_impuls():
    """Width of the pulse = from the OUT that sets A33 bit 4 to the OUT that clears it: the instructions between them and the second OUT
    (Z8001: NOP 7 cycles, OUT port,Rs 12).  Demanded: at least the width the original has at 4 MHz (one NOP: 19 cycles = 4.75 us)."""
    s = re.sub(r"![^!]*!", "", quelle("plus", "low.s"))
    rumpf = s[s.index("\n_mapaddr:"):s.index("end _p_low")]
    zeilen = [z.split() for z in rumpf.splitlines() if z.split()]
    outs = [i for i, z in enumerate(zeilen) if z[0] == "out"]
    assert len(outs) == 2
    dazwischen = zeilen[outs[0] + 1:outs[1]]
    assert dazwischen and all(z == ["nop"] for z in dazwischen)
    takte = 7 * len(dazwischen) + 12
    assert takte / MHZ * 1e6 >= 19 / 4_000_000 * 1e6


def test_em_mhz_erreicht_den_emulator(monkeypatch, tmp_path):
    """kregress --em-mhz -> MUTOS_EMOPT -> command line of the hard disk builds (cpa_lauf reads MUTOS_EMOPT already)."""
    import hdrun
    import kregress
    monkeypatch.setattr(hdrun.emu, "binary", lambda name: name)
    assert kregress.emopt_takt(8, None) == "--em-mhz 8"
    assert kregress.emopt_takt(8, "--em-zufall 3") == "--em-zufall 3 --em-mhz 8"
    monkeypatch.setenv("MUTOS_EMOPT", kregress.emopt_takt(8, None))
    cmd = hdrun.befehlszeile("em256", "p.img.gz", None, "x.dbg")
    assert cmd[cmd.index("--em-mhz") + 1] == "8"
    monkeypatch.delenv("MUTOS_EMOPT")
    assert "--em-mhz" not in hdrun.befehlszeile("em256", "p.img.gz", None, "x.dbg")


def test_kregress_maskiert_die_tageszeit_nur_bei_anderem_takt(monkeypatch, tmp_path):
    """b6 (`date`) at 8 MHz is printed seconds earlier than the reference of the 4 MHz run."""
    import kregress
    import kregress_katalog as kat
    t = dict(next(x for x in kat.katalog() if x["name"] == "b6"), regel=None)
    (tmp_path / "plus").mkdir()
    (tmp_path / "plus" / "b6.txt").write_text("Mon Oct 26 13:06:22 GMT 2026\n")
    monkeypatch.setattr(kregress, "SOLL_DIR", str(tmp_path))
    erg = {"b6": b"Mon Oct 26 13:06:17 GMT 2026\n"}
    monkeypatch.delenv("MUTOS_EMOPT", raising=False)
    assert kregress.bewerten_test(t, "plus", erg)[0] == "ABWEICHUNG"
    monkeypatch.setenv("MUTOS_EMOPT", "--em-mhz 4")
    assert kregress.bewerten_test(t, "plus", erg)[0] == "ABWEICHUNG"
    monkeypatch.setenv("MUTOS_EMOPT", "--em-mhz 8")
    assert kregress.bewerten_test(t, "plus", erg)[0] == "gleich"
    erg = {"b6": b"Tue Oct 27 13:06:17 GMT 2026\n"}          # the date itself is still compared
    assert kregress.bewerten_test(t, "plus", erg)[0] == "ABWEICHUNG"


# ---- guest -------------------------------------------------------------------------------------------------------------

# PUTC of mutoscpa (every character of the console): push af .. push iy, ld c,a; the image starts at 9000H
PUTC_CODE = bytes.fromhex("F5C5D5E5DDE5FDE54FCD")


def konsolenzeichen(log):
    """the characters mutoscpa handed to the BIOS console (logpoint on PUTC)"""
    with open(log, errors="replace") as f:
        werte = re.findall(r"^\[lp\][^\n]*\bA=(\d+)\(0x", f.read(), re.M)
    return "".join(chr(int(w)) for w in werte)


@pytest.mark.gast
def test_viele_kernelmeldungen_8mhz(tmp_path, monkeypatch):
    import cpa
    import cpa_disk
    import cpa_lauf
    kern = os.environ.get("K1520_PLUS_KERNEL")
    if not os.environ.get("K1520_PLUS") or not kern or cpa.fehlt(werkzeug=True):
        pytest.skip("guest test: K1520_PLUS=1 and K1520_PLUS_KERNEL, emulator and CP/A tool chain")
    with open(PROJECT_ROOT / "mutos-plus" / "mutos_io" / "mutoscpa.bin", "rb") as f:
        abbild = f.read()
    assert abbild.count(PUTC_CODE) == 1
    haken = tmp_path / "haken.dbg"
    haken.write_text("lp 0x%04X A\nkeys r\n" % (0x9000 + abbild.index(PUTC_CODE)))
    monkeypatch.setenv("MUTOS_CPA_HOOK", str(haken))
    monkeypatch.setenv("MUTOS_EMOPT", "--em-mhz 8")
    arbeit = str(tmp_path)
    with open(kern, "rb") as f:
        boot = cpa_disk.bootdiskette(arbeit, kernel=f.read())
    # fill the floppy on D: cat goes on writing after the disk is full, so the kernel prints one message after the other while
    # cat reads from the floppy and the U880 writes to it
    befehle = ["for i in 1 2 3 4 5 6 7 8 9 0 a b c d e f g h i j k l m n; do cat /bin/sh >>/mnt/voll; done; cat x >/tmp/ok"]
    aus = {}
    erg = cpa_lauf.lauf(str(tmp_path / "boot"), [{"x": "x\n"}], befehle, ["ok"], boot_hfe=boot, ausgabe=aus, schirm=True,
                        haenger=True, wanduhr=1500)
    assert aus["haenger"] is None and erg["ok"] == b"x\n"
    text = konsolenzeichen(aus["log"]).replace("\r", "")
    meldungen = len(re.findall(r"no space on dev \d+/\d+\n", text))
    rest = re.sub(r"no space on dev \d+/\d+\n", "", text)
    assert not re.search(r"spac|on dev|ce on", rest), "damaged messages: %r" % re.findall(r".{0,20}(?:spac|on dev|ce on).{0,20}", rest)[:8]
    assert meldungen >= 100, "only %d messages: the test did not provoke the case" % meldungen
