"""Plan 65 L2: tty2 on SIO A33 channel B (52H/53H, IFSS, X5) in mutoscpa, settings in the M8KCFG block bytes 47..50.

Fast: sources and defaults (the room that is left in mutoscpa, the block layout, the CFGTAB cells).
Guest (`gast`, K1520_PLUS_KERNEL): (a) the OUTs of the serial initialisation with tty2 values; (b) M8KCFG: typed answers -> bytes 47..50; (c) characters in both
directions over the emulator lines X5 (tty2) and X6 (tty1) through the Python binding (tools/plus/seriell_lauf.py), (d) the line parameters the guest programs
reach the emulator (baud, data bits, parity of the serial status).  Red without the change: the old mutoscpa sends tty2 over channel A (X6).
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import subprocess
import sys
import time

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import cpa  # noqa: E402
from test_plus_cpa_lader import LINIEN, _block, _cfg_lauf, _com, _com_von, _dialog, _need  # noqa: E402
from test_plus_cpa_k4 import STANDARD, TTY2, _init_outs, _soll, _werte_com  # noqa: E402

gast = pytest.mark.gast
SRC = pfade.pfad("mutos_io", "cpa", "src", "mutoscpa.mac")
BOOT = pfade.pfad("mutos_io", "cpa", "src", "m8kboot.mac")
TTY2_ANDERS = (0x02, 0xC1, 0x44, 0x68)        # 4800 8N1 on channel B


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    return open(datei, "rb").read()


# ------------------------------------------------------------------------------------------------------------------------- fast

def test_quelle_kanal_b_und_felder():
    """mutoscpa: tty2 has its own sender over 52H/53H and its CTC 59H; M8KBOOT copies the bytes 47..50 to CFGTAB+18..21 (not +16/+17, the M8KBOOT cells)."""
    q = SRC.read_text(encoding="latin-1")
    assert re.search(r"^TTY2_AUS:\n\tLD IY,AUF4\n\tLD HL,TTY2_FERTIG\n\tLD DE,SIOB_SENDEN", q, re.M)
    assert "OUT (52H),A" in q and "OUT (53H),A" in q and "V_SIOB_RUECK" in q and "SIO_TC2" in q
    assert re.search(r"LD A,\(CFGTAB\+18\).*\n\tLD \(SIO_TC2\+1\),A\n\tLD A,\(CFGTAB\+19\).*\n\tLD \(TAB_SIO_B\+8\),A\n(?:\tCALL RXM_B\n)?\tLD A,\(CFGTAB\+20\).*\n\tLD \(TAB_SIO_B\+4\),A\n"
                     r"\tLD A,\(CFGTAB\+21\).*\n\tLD \(TAB_SIO_B\+6\),A", q)
    b = BOOT.read_text(encoding="latin-1")
    assert "CFGLEN\tEQU\t51" in b and "LD\tDE,CFGTAB+18" in b


def test_block_laenge_und_defaults():
    com = _com()
    i = _block(com)
    blk = com[i:i + 128]
    assert blk[7] == 51 and blk[47:51] == bytes(TTY2) and not any(blk[51:127])


def test_platz_in_mutoscpa():
    """The image did not grow: the segments end where they ended, CFGTAB is still at the address M8KBOOT knows (build.py --check), and the room that is
    left is reported by the print below (-s)."""
    import cpa_disk
    try:
        b = cpa_disk._build()
    except SystemExit as e:         # exit 77: M80/emulator tool chain missing (CLAUDE.md: skip, not fail)
        if e.code == 77:
            pytest.skip("CP/M tool chain missing")
        raise
    m = b.marken()
    print("room left: segment 9000H %d B, segment 9400H %d B, filler behind the sender of channel B %d B"
          % (0x9400 - m["SEG9000E"], 0xA400 - m["SEG9400E"], 36))
    assert m["SEG9000E"] <= 0x9400 and m["SEG9400E"] <= 0xA400 and m["SEGA400E"] <= 0xB936
    assert b.pruefe_cfgtab() == []


# ------------------------------------------------------------------------------------------------------------------------- guest: M8KCFG

@gast
def test_m8kcfg_tty2_tippen(tmp_path):
    """Typed answers for tty2 (4800 baud, 8 bits, no parity) -> block bytes 47..50, used length 51; the prompts and the summary show them."""
    _need()
    arbeit = str(tmp_path)
    dlg = _dialog("", "", "Y", linie=("",) * 7 + ("4800", "8", "N"))
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True)
    for z in ("tty2 baud rate (9600/4800/2400/1200/600/300/150/75) [9600]", "tty2 data bits (7/8) [7]", "tty2 parity (N/O/E) [O]",
              "tty2 baud   : 4800", "tty2 bits   : 8", "tty2 parity : N", "M8KCFG: SAVED"):
        assert z in log, z
    neu = _com_von(arbeit, plat)
    i = _block(neu)
    assert neu[i + 7] == 51 and tuple(neu[i + 47:i + 51]) == TTY2_ANDERS and sum(neu[i:i + 128]) % 256 == 0
    assert neu[i + 40:i + 47] == _com()[i + 40:i + 47], "tty1 and printer unchanged"


# ------------------------------------------------------------------------------------------------------------------------- guest: init OUTs

@gast
@pytest.mark.parametrize("laenge,soll", [(51, _soll(STANDARD, TTY2_ANDERS)), (47, _soll(STANDARD, TTY2))])
def test_init_outs_tty2(tmp_path, laenge, soll):
    """CTC 59H and channel B get the bytes of the block (length 51); a block of the used length 47 keeps the defaults of the image."""
    _need()
    outs = _init_outs(str(tmp_path), _werte_com(STANDARD, laenge=laenge, tty2=TTY2_ANDERS))
    assert outs == soll, outs


# ------------------------------------------------------------------------------------------------------------------------- guest: characters over X5 and X6

def _cmd_datei(name):
    import gast_as
    import gastbau
    sub = "etc/" if name == "mknod" else "bin/"
    import tempfile
    d = tempfile.mkdtemp(prefix="l2cmd_")        # fresh directory per call: the DiskTool refuses to overwrite
    subprocess.run([gast_as.disktool(), "get", gast_as.disk(gastbau.CMD_HFE), sub + name, "--to", d], check=True, stdout=subprocess.DEVNULL)
    return open(os.path.join(d, sub + name), "rb").read()


def _kern_alt():
    """A kernel of capability < 3 for the guards that run the mutoscpa of before plan 65 (the block delivery of capability 3 needs the new mutoscpa):
    K1520_PLUS_KERNEL itself if it is one, else K1520_PLUS_KERNEL_ALT, else skip."""
    k = _kern()
    if int(k[0x23E:0x23E + 24].split(b"\0")[0].decode("ascii")[-1]) < 3:
        return k
    alt = os.environ.get("K1520_PLUS_KERNEL_ALT")
    if not alt:
        pytest.skip("kernel capability 3 needs the new mutoscpa: set K1520_PLUS_KERNEL_ALT to a kernel of capability < 3")
    return open(alt, "rb").read()


def _leitungen(tmp_path, io_quelle=None, com=None, werte=None):
    """Boot with the lines X6 (index 0) and X5 (index 1) connected; the nodes /tmp/tty1, /tmp/tty2 made; returns (guest, line 0, line 1)."""
    import seriell_lauf as S
    dateien = {"mknod": _cmd_datei("mknod"), "dd": _cmd_datei("dd"), "tx1": b"tx-via-tty1-ok\n", "tx2": b"tx-via-tty2-ok\n"}
    try:
        g = S.Gast(str(tmp_path), _kern_alt() if io_quelle else _kern(), dateien, io_quelle=io_quelle, com=com)
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    l1, l2 = g.leitung(0), g.leitung(1)
    g.anmelden()
    return g, l1, l2


def _lauf_beide_richtungen(g, nr, leitung, andere, text_tx, rx):
    """Node /tmp/ttyN, send `text_tx` out of the guest (cat file), then let the guest read a line that the host sends on `leitung`."""
    g.kommando("chmod 666 /mnt/mknod /mnt/dd")
    g.kommando("/mnt/mknod /tmp/tty%d c 0 %d" % (nr, nr))
    leitung.puffer.clear()
    andere.puffer.clear()
    g.kommando("cat /mnt/tx%d >/tmp/tty%d" % (nr, nr))
    g.laufe(30_000_000)
    tx = bytes(leitung.puffer)
    fremd = bytes(andere.puffer)
    g.tippe("/mnt/dd if=/tmp/tty%d of=/tmp/rx%d bs=64 count=1;cat /tmp/rx%d;cat e%d\r" % (nr, nr, nr, 80 + nr))
    g.laufe(60_000_000)
    leitung.sende(rx + b"\r")
    g.warte("ENDE%d" % (80 + nr), 600_000_000)
    return tx, fremd, g.bild()


@gast
def test_zeichen_in_beide_richtungen_tty1_und_tty2(tmp_path):
    """tty2: what the guest writes to /dev/tty2 arrives on the line X5 (not on X6), and a line that the host sends on X5 is read by the guest from tty2;
    the same for tty1 on X6.  The serial status of the emulator shows what the guest programmed (9600 baud, 7 bit, odd parity)."""
    _need()
    g, l1, l2 = _leitungen(tmp_path)
    try:
        for i in (0, 1):
            st = g.e.serial_status(i)
            assert (st.baud_nenn, st.daten, st.paritaet) == (9600, 7, 1), (i, st)
        tx2, fremd, bild = _lauf_beide_richtungen(g, 2, l2, l1, "tx-via-tty2-ok", b"rx-from-x5-77")
        assert b"tx-via-tty2-ok" in tx2, tx2
        assert b"tx-via-tty2-ok" not in fremd, "tty2 output leaked to the V.24 line"
        assert "rx-from-x5-77" in bild
        tx1, fremd, bild = _lauf_beide_richtungen(g, 1, l1, l2, "tx-via-tty1-ok", b"rx-from-x6-55")
        assert b"tx-via-tty1-ok" in tx1, tx1
        assert b"tx-via-tty1-ok" not in fremd
        assert "rx-from-x6-55" in bild
        assert "panic" not in bild
    finally:
        g.ende()


@gast
def test_alter_mutoscpa_sendet_tty2_ueber_kanal_a(tmp_path):
    """Red without the change, kept as a guard that the test sees the difference: the mutoscpa and M8KBOOT of before plan 65 L2 (git 1d51251)
    send tty2 output over channel A, so the text shows on X6 and nothing arrives on X5."""
    _need()
    try:
        alt_mac = subprocess.run(["git", "-C", str(PROJECT_ROOT), "show", "1d51251:mutos_io/cpa/src/mutoscpa.mac"], capture_output=True, check=True).stdout
        alt_com = subprocess.run(["git", "-C", str(PROJECT_ROOT), "show", "1d51251:mutos_io/cpa/m8kboot.com"], capture_output=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("commit 1d51251 not available")
    quelle = tmp_path / "alt_mutoscpa.mac"
    quelle.write_bytes(alt_mac)
    g, l1, l2 = _leitungen(tmp_path / "g", io_quelle=str(quelle), com=alt_com)
    try:
        g.kommando("chmod 666 /mnt/mknod")
        g.kommando("/mnt/mknod /tmp/tty2 c 0 2")
        l1.puffer.clear()
        l2.puffer.clear()
        g.kommando("cat /mnt/tx2 >/tmp/tty2")
        g.laufe(30_000_000)
        assert b"tx-via-tty2-ok" in bytes(l1.puffer) and b"tx-via-tty2-ok" not in bytes(l2.puffer)
    finally:
        g.ende()


@gast
def test_baud_aus_dem_block_erreicht_den_emulator(tmp_path):
    """The block values for tty2 (4800 8N1) reach the SIO and the CTC: the serial status of X5 shows 4800 baud, 8 data bits, no parity (clock source CTC A34 K1)."""
    _need()
    import seriell_lauf as S
    try:
        g = S.Gast(str(tmp_path), _kern(), {}, com=_werte_com(STANDARD, laenge=51, tty2=TTY2_ANDERS))
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    try:
        st = g.e.serial_status(1)
        assert (st.baud_nenn, st.daten, st.paritaet) == (4800, 8, 0), st
        st0 = g.e.serial_status(0)
        assert (st0.baud_nenn, st0.daten, st0.paritaet) == (9600, 7, 1), "tty1 unchanged"
    finally:
        g.ende()
