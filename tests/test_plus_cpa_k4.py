"""Plan 54 K4: line parameters of the printer and of tty1 (M8KBOOT patch block 40..46, CFGTAB+9..15, M8KCFG dialog).

The block holds ready register bytes: printer WR3, WR4, WR5; tty1 CTC time constant, WR3, WR4, WR5.
Fast: register values of the checked-in block.
Guest (`gast`): (a) default block: the OUTs of the serial initialisation are those of the build before K4;
(b) changed values appear in the OUTs, typed in M8KCFG and set directly; (c) printer and tty1 still print the same characters;
(d) blocks of the used length 31 and 40 give the default OUTs, M8KCFG upgrades them.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import cpa  # noqa: E402
from test_plus_cpa_lader import HDFRAGEN, LINIEN, UHRFRAGE, WURZELFRAGE, _block, _cfg_lauf, _com, _com_von, _dialog, _need, _neu_summe  # noqa: E402
from test_plus_cpa_k3 import _alter_block  # noqa: E402
import test_plus_cpa_io as io  # noqa: E402

gast = pytest.mark.gast

#        printer WR3, WR4, WR5   tty1 TC, WR3, WR4, WR5
STANDARD = (0x41, 0x4D, 0x28, 0x01, 0x41, 0x45, 0x28)      # 7O2;  9600 7O1
ANDERS = (0xC1, 0x44, 0x68, 0x02, 0xC1, 0x44, 0x68)        # 8N1;  4800 8N1
DRITTE = (0x41, 0x4F, 0x28, 0x80, 0x41, 0x47, 0x28)        # 7E2;  75   7E1
PORTS = ["50", "51", "52", "53", "58", "59", "5A", "5B", "5E", "5F"]


TTY2 = (0x01, 0x41, 0x45, 0x28)      # plan 65 L2: tty2 CTC 59H time constant, WR3, WR4, WR5 (default 9600 7O1)


def _soll(w=STANDARD, u=TTY2):
    """OUT sequence (port, value) of mutoscpa INIT: keyboard clock, SIO A33 (CTC 5AH, CTC 59H = tty2 clock, channel A, channel B), printer."""
    p3, p4, p5, tc, t3, t4, t5 = w
    tc2, u3, u4, u5 = u
    f = [("58", 5), ("58", 1), ("5A", 7), ("5A", tc), ("59", 7), ("59", tc2)]
    f += [("51", v) for v in (0x18, 4, t4, 5, t5, 3, t3, 1, 0x1E)]
    f += [("53", v) for v in (0x18, 2, 0x30, 4, u4, 5, u5, 3, u3, 1, 0x1E)]
    f += [("58", 7), ("58", 1)]
    f += [("5F", v) for v in (0x18, 0x18, 4, p4, 3, p3, 5, p5, 2, 0xF0)]
    return f


# measured with the checked-in build BEFORE plan 54 K4 (commit 00a8564, same run as _init_outs below)
VOR_K4 = [(p, int(v, 16)) for p, v in (x.split(":") for x in (
    "58:05 58:01 5A:07 5A:01 51:18 51:04 51:45 51:05 51:28 51:03 51:41 51:01 51:1E "
    "53:18 53:02 53:30 53:04 53:45 53:05 53:28 53:03 53:41 53:01 53:1E 58:07 58:01 "
    "5F:18 5F:18 5F:04 5F:4D 5F:03 5F:41 5F:05 5F:28 5F:02 5F:F0").split())]


# measured with the build of plan 65 L2 on the same run: VOR_K4 plus the init of CTC 59H (clock of tty2) behind that of 5AH
VOR_L2 = VOR_K4[:4] + [("59", 7), ("59", 1)] + VOR_K4[4:]


def _werte_com(werte=STANDARD, laenge=47, tty2=None):
    """m8kboot.com with the K4 bytes 40..46 changed (checksum fixed); tty2 = the four bytes 47..50 (plan 65 L2) when given."""
    com = _com()
    i = _block(com)
    blk = bytearray(com[i:i + 128])
    blk[7] = laenge
    blk[40:47] = bytes(werte)
    if tty2:
        blk[47:51] = bytes(tty2)
    _neu_summe(blk)
    return com[:i] + bytes(blk) + com[i + 128:]


def _block40():
    """Block as written by plan 54 K3: used length 40, bytes 40..126 zero."""
    return _werte_com((0,) * 7, laenge=40)


def _init_outs(arbeit, com):
    """Boot to the operator mask, watch the serial ports, press r: all OUTs of the first 8 million cycles."""
    import cpa_disk
    os.makedirs(arbeit, exist_ok=True)
    platte = cpa_disk.bootdiskette(arbeit, com=com)
    import gast_as
    b, d = (cpa.diskette(arbeit, n + ".hfe", cpa.GIDE_SYS) for n in "bd")
    # since plan 54b mutoscpa reaches INIT only with a root disk in C:
    c = cpa.diskette(arbeit, "c.hfe", gast_as.disk("a5120_mutos8000_root_mfm.hfe"))
    z = ["iow 0x" + p for p in PORTS]
    z += ["keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000', "g 3000000", "keys r", "g 8000000"]
    log = cpa.lauf_dbg(arbeit, z, platte, b, c, d, laufwerke=cpa_disk.LAUFWERKE, name="outs")
    return [(p, int(v, 16)) for p, v in re.findall(r"\[io\] c\d+\s+OUT \(([0-9A-F]{2})H\)=([0-9A-F]{2})", log)]


# ------------------------------------------------------------------------------------------ fast

def test_standardbytes_und_formel():
    com = _com()
    i = _block(com)
    assert com[i + 40:i + 47] == bytes(STANDARD)
    assert _soll() == VOR_L2
    assert com[i + 47:i + 51] == bytes(TTY2)
    # WR4 = x16 (40H) | stop bits (04H = 1, 0CH = 2) | parity (0 none, 1 odd, 3 even); 2457600 / 16 / TC / 16 = baud
    assert STANDARD[1] == 0x40 | 0x0C | 0x01 and STANDARD[5] == 0x40 | 0x04 | 0x01
    assert [2457600 // 256 // tc for tc in (1, 2, 4, 8, 16, 32, 64, 128)] == [9600, 4800, 2400, 1200, 600, 300, 150, 75]
    assert all(2457600 % (256 * tc) == 0 for tc in (1, 2, 4, 8, 16, 32, 64, 128))


@gast
def test_cfgtab_vorbesetzung_gleich_block():
    """The defaults compiled into the image (used for old blocks) are those of the block of m8kboot.com."""
    _need()
    import cpa_disk
    b = cpa_disk._build()
    img = b.abbild()
    adr = b.marken()["CFGTAB"] - 0x9000
    com = _com()
    i = _block(com)
    assert img[adr:adr + 16] == com[i + 31:i + 47] == b.DEFAULTS[:16]
    assert img[adr + 18:adr + 22] == com[i + 47:i + 51] == b.DEFAULTS[16:20]      # plan 65 L2: tty2 at CFGTAB+18..21 (+16/+17 are cells of M8KBOOT)


# ------------------------------------------------------------------------- (a), (b), (d): OUTs

@gast
@pytest.mark.parametrize("com,soll", [
    ("standard", VOR_L2), ("anders", None), ("laenge31", VOR_L2), ("laenge40", VOR_L2)])
def test_init_outs(tmp_path, com, soll):
    _need()
    bau = {"standard": _com, "anders": lambda: _werte_com(ANDERS), "laenge31": _alter_block, "laenge40": _block40}
    outs = _init_outs(str(tmp_path), bau[com]())
    assert outs == (soll or _soll(ANDERS)), outs


# ------------------------------------------------------------------------- (b): typed dialog

@gast
def test_m8kcfg_tippen_und_booten(tmp_path):
    """Typed answers, invalid ones asked again -> bytes 40..46; M8KBOOT with that file programs them."""
    _need()
    arbeit = str(tmp_path)
    dlg = []

    def schritt(antwort, warte):
        dlg.extend(["keys " + antwort + "\\r", 'gscreen "%s" 300000000' % warte, "g 3000000"])
    for w in ("Load drive", "Unit 0 drive", "Unit 1 drive", "Unit 2 drive", "Unit 3 drive", "Unit 0 type", "Unit 1 type",
              "Unit 2 type", "Unit 3 type", *HDFRAGEN, WURZELFRAGE, "Autostart", LINIEN[0]):
        schritt("", w)
    schritt("9", "Invalid answer")          # no 9 data bits
    schritt("8", LINIEN[1])
    schritt("n", LINIEN[2])                 # lower case accepted
    schritt("1", LINIEN[3])
    schritt("19200", "Invalid answer")      # not derivable from the CTC clock
    schritt("4800", LINIEN[4])
    schritt("8", LINIEN[5])
    schritt("N", LINIEN[6])
    schritt("", LINIEN[7])                  # plan 65 L2: tty2 keeps its defaults
    schritt("", LINIEN[8])
    schritt("", LINIEN[9])
    schritt("", UHRFRAGE)
    schritt("", "Save? (Y/N)")
    dlg += ["keys Y", 'gscreen "M8KCFG: SAVED" 300000000']
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True)
    assert log.count("Invalid answer") >= 2 and "M8KCFG: SAVED" in log, log[-3000:]
    for z in ("Printer data bits (7/8) [7]", "Printer parity (N/O/E) [O]", "Printer stop bits (1/2) [2]", "[9600]",
              "tty1 data bits (7/8) [7]", "tty1 parity (N/O/E) [O]",
              "Printer bits: 8", "Printer par.: N", "Printer stop: 1", "tty1 baud   : 4800", "tty1 bits   : 8", "tty1 parity : N"):
        assert z in log, z
    neu = _com_von(arbeit, plat)
    i = _block(neu)
    assert tuple(neu[i + 40:i + 47]) == ANDERS, neu[i + 40:i + 47].hex()
    assert neu[i + 7] == 51 and sum(neu[i:i + 128]) % 256 == 0     # plan 65 L2: M8KCFG writes the used length 51
    assert neu[:i + 7] == _com()[:i + 7] and neu[i + 8:i + 40] == _com()[i + 8:i + 40] and neu[i + 47:i + 127] == _com()[i + 47:i + 127]
    assert _init_outs(os.path.join(arbeit, "boot"), neu) == _soll(ANDERS)


@gast
def test_m8kcfg_zweiter_durchgang(tmp_path):
    """From the changed values: the prompts show them; even parity, 2 stop bits, 75 baud, 7 bits."""
    _need()
    arbeit = str(tmp_path)
    dlg = _dialog("", "", "Y", linie=("7", "e", "2", "75", "7", "E"))
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _werte_com(ANDERS)}, dlg, rw=True)
    for z in ("Printer data bits (7/8) [8]", "Printer parity (N/O/E) [N]", "Printer stop bits (1/2) [1]", "[4800]",
              "tty1 data bits (7/8) [8]", "tty1 parity (N/O/E) [N]", "M8KCFG: SAVED"):
        assert z in log, z
    neu = _com_von(arbeit, plat)
    i = _block(neu)
    assert tuple(neu[i + 40:i + 47]) == DRITTE, neu[i + 40:i + 47].hex()


@gast
def test_m8kcfg_return_behaelt_und_alter_block_40(tmp_path):
    """All Return on a K3 block (length 40): shows the defaults, writes length 51 with them (the K4 and plan 65 L2 fields)."""
    _need()
    arbeit = str(tmp_path)
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _block40()}, _dialog("", "", "Y"), rw=True)
    assert "M8KCFG: SAVED" in log and "tty1 baud   : 9600" in log, log[-3000:]
    assert _com_von(arbeit, plat) == _com()


# ------------------------------------------------------------------------- (c): output with changed values

@gast
def test_drucker_tty1_geaendert(tmp_path):
    """8N1 / 4800 8N1: jobs end normally, same bytes on 5EH and 44 characters on 50H as with the defaults (C4.1); the free
    area of segment 9000H behind CFG_SERIAL stays zero."""
    _need()
    arbeit = str(tmp_path)
    sys.path.insert(0, str(pfade.pfad("mutos_io", "cpa")))
    import cpa_disk
    ende = cpa_disk._build().marken()["SEG9000E"]
    log, sym = io._lp_lauf(arbeit, com=_werte_com(ANDERS), nach=["save %s/frei.bin 0x%04X 0x%04X" % (arbeit, ende, 0x9400 - ende)])
    scr = cpa._alles(log)
    assert "MARK4" in scr and "fatal error" not in scr and "panic" not in scr
    pos = [log.find('(dbg) gscreen "MARK%d"' % k) for k in (2, 3, 4)]
    lp, tty = log[pos[0]:pos[1]], log[pos[2]:]
    assert io._ports(lp, "5EH") == io.UDOS_LP_MOTD
    assert len(io._logpunkte(log, sym["PRN_ENDOK"])) == 4 and not io._logpunkte(log, sym["PRN_TCALL"])
    assert len(io._ports(tty, "50H")) == 44 and io._ports(tty, "50H").startswith(b"\r\nMUTOS 8000 V.1.0\r\n")
    frei = open(os.path.join(arbeit, "frei.bin"), "rb").read()
    assert len(frei) == 0x9400 - ende and not any(frei), "something writes into the gap"
