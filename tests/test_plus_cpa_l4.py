"""Plan 65 L4: receive path of the serial lines (mutoscpa ring -> kernel).

Host: the rings RING1/RING2 of mutoscpa (512 bytes, aligned to 200H, 16-bit pointers) lie between the code segment BF40H and the stack (STKBOT).
Guest (`gast`, K1520_PLUS_KERNEL, emulator project): bursts of 64 / 200 / 448 characters at 9600 baud into tty1 (X6) and tty2 (X5), raw mode without echo,
read by `dd`: no character is dropped by the ring (V_VERLUST unchanged, pushed == burst).  Red with the mutoscpa of the previous state (ring of 40 slots).
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))

gast = pytest.mark.gast
SRC = pfade.pfad("mutos_io", "cpa", "src", "mutoscpa.mac")
VORHER = "04dab84"       # state before the L4 ring change


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    return open(datei, "rb").read()


def _kern_alt():
    """Kernel of capability < 3 for the red guard with the mutoscpa of before L4 (a capability-3 kernel posts receive requests that mutoscpa 04dab84 does not know)."""
    k = _kern()
    if int(k[0x23E:0x23E + 24].split(b"\0")[0].decode("ascii")[-1]) < 3:
        return k
    alt = os.environ.get("K1520_PLUS_KERNEL_ALT")
    if not alt:
        pytest.skip("set K1520_PLUS_KERNEL_ALT to a kernel of capability < 3")
    return open(alt, "rb").read()


def _marken():
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import importlib.util as U
    sp = U.spec_from_file_location("cpab", str(pfade.pfad("mutos_io", "cpa", "build.py")))
    b = U.module_from_spec(sp)
    sp.loader.exec_module(b)
    return b.marken()


def test_ringe_zwischen_code_und_stapel():
    """RING1/RING2 aligned to 200H (RP_NEXT wraps on the pointer), behind the code segment BF40H, below STKBOT; the stack below INITSP keeps >= 1 KB."""
    m = _marken()
    t = SRC.read_text(encoding="ascii")
    stk = int(re.search(r"^STKBOT\s+EQU\s+0([0-9A-F]+)H", t, re.M).group(1), 16)
    assert m["RING1"] % 0x200 == 0 and m["RING2"] == m["RING1"] + 0x200
    assert m["SEGBF40E"] <= m["RING1"] and m["SEGB936E"] <= m["SEGBF40"]
    assert m["RING2"] + 0x200 <= stk
    assert m["SEG4_BASE" if "SEG4_BASE" in m else "SEGC8B6"] - stk >= 0x200


@gast
def test_m8kcfg_handshake_rts_cts(tmp_path):
    """M8KCFG tty1: 8 bits, parity N, handshake R -> block bytes 44..46 = WR3 E1H (8 bits, auto enables), WR4 44H, WR5 EAH (8 bits, DTR, RTS); the default stays 7O1 without handshake."""
    from test_plus_cpa_lader import LINIEN, _block, _cfg_lauf, _com, _com_von, _dialog, _need
    _need()
    assert LINIEN[6] == "tty1 handshake"
    arbeit = str(tmp_path)
    dlg = _dialog("", "", "Y", linie=("",) * 4 + ("8", "N", "R"))
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True)
    for z in ("tty1 handshake (N/R=RTS+CTS) [N]", "tty1 handshk: R", "M8KCFG: SAVED"):
        assert z in log, z
    neu = _com_von(arbeit, plat)
    i = _block(neu)
    assert tuple(neu[i + 44:i + 47]) == (0xE1, 0x44, 0xEA), neu[i + 44:i + 47].hex()
    assert tuple(_com()[i + 44:i + 47]) == (0x41, 0x45, 0x28), "the shipped default is 7O1 without handshake"
    assert sum(neu[i:i + 128]) % 256 == 0


@gast
@pytest.mark.parametrize("variante", ["neu", "alt"])
def test_buendel_ohne_verlust(tmp_path, variante):
    """Bursts of 64, 200 and 448 characters on both lines: nothing is dropped by the ring.  `alt` = the ring of 40 slots (the test must be red there)."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_burst as SB
    import seriell_lauf as S
    kw = {}
    if variante == "alt":
        q = tmp_path / "alt.mac"
        q.write_bytes(subprocess.run(["git", "show", "%s:mutos_io/cpa/src/mutoscpa.mac" % VORHER], cwd=str(PROJECT_ROOT), check=True, stdout=subprocess.PIPE).stdout)
        kw = dict(io_quelle=str(q), com=subprocess.run(["git", "show", "%s:mutos_io/cpa/m8kboot.com" % VORHER], cwd=str(PROJECT_ROOT), check=True, stdout=subprocess.PIPE).stdout)
    try:
        erg = SB.messen(str(tmp_path / "m"), _kern_alt() if variante == "alt" else _kern(), [64, 200, 448], [0, 1], **kw)
    except S.Fehlt as e:
        pytest.skip(str(e))
    if variante == "neu":
        for r in erg:
            assert r["dropped"] == 0 and r["pushed"] == r["n"], r
    else:
        assert any(r["dropped"] > 0 for r in erg if r["n"] >= 200), erg


# ------------------------------------------------------------------------------------------------------------------- step 2b / 3 (kernel capability 3)

def _kern3():
    k = _kern()
    kette = k[0x23E:0x23E + 24].split(b"\0")[0].decode("ascii")
    if not kette.endswith(" 3") and int(kette[-1]) < 3:
        pytest.skip("kernel capability %s < 3 (block delivery of plan 65 L4 missing)" % kette)
    return k


@gast
def test_blockuebergabe_buendel_vollstaendig(tmp_path):
    """Capability-3 kernel: bursts of 64 / 200 / 448 characters at 9600 baud on tty1 and tty2 reach `dd bs=1 count=N` complete (nothing dropped by the ring; the
    kernel withholds the receive request while its raw queue is full, the ring takes the rest: backpressure)."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_burst as SB
    import seriell_lauf as S
    try:
        erg = SB.messen(str(tmp_path / "m"), _kern3(), [64, 200, 448], [0, 1])
    except S.Fehlt as e:
        pytest.skip(str(e))
    for r in erg:
        assert r["dropped"] == 0 and r["pushed"] == r["n"] and r["popped"] == r["n"] and r["dd_done"], r


@gast
@pytest.mark.parametrize("kernel", ["neu", "alt"])
def test_abfuehrung_haelt_mit_der_leitung_schritt(tmp_path, kernel):
    """A reader that takes whole blocks (`cat`): with the capability-3 kernel the last character of a 448-byte burst is handed to the kernel at once (measured
    0 cycles after the last one was received, ring never above 22); with the kernel of the one-character-per-vector delivery (`K1520_PLUS_KERNEL_ALT`, optional)
    it needs about 1.9 million cycles (0.8 s) more.  Red for the old kernel."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_burst as SB
    import seriell_lauf as S
    if kernel == "neu":
        k = _kern3()
    else:
        alt = os.environ.get("K1520_PLUS_KERNEL_ALT")
        if not alt:
            pytest.skip("set K1520_PLUS_KERNEL_ALT to a kernel of capability < 3 for the red check")
        k = open(alt, "rb").read()
    try:
        erg = SB.messen(str(tmp_path / "m"), k, [448], [0], leser="sleep")
    except S.Fehlt as e:
        pytest.skip(str(e))
    r = erg[0]
    assert r["dropped"] == 0 and r["pushed"] == 448 and r["popped"] == 448, r
    if kernel == "neu":
        assert r["last_pop"] - r["last_push"] < 200_000, r
        assert r["max_ring"] < 100, r
    else:
        assert r["last_pop"] - r["last_push"] > 1_000_000, r


@gast
def test_originalkernel_mit_neuem_mutoscpa(tmp_path):
    """The ORIGINAL kernel (capability 0, no receive request) with the new mutoscpa: boot, login on tty1 (X6) and a short session, i.e. the single-character
    path of the ring still works; the block mode of the DCB (bit 2 of DCB7+22) stays off."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_burst as SB
    import seriell_lauf as S
    import wurzel_tty2 as W
    from test_plus_cpa_lader import _kernel
    kern = _kernel(str(tmp_path))
    wurzel = W.patch(emu.mutos_disk("a5120_mutos8000_root_mfm.hfe"), str(tmp_path / "root.hfe"))
    m = SB._marken()
    try:
        g = S.Gast(str(tmp_path / "g"), kern, {"x": b"x\n"}, wurzel=wurzel)
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    try:
        l1 = g.leitung(0)
        g.leitung(1)
        g.anmelden()
        g.e.key_press(ord("z"), False, True)
        g.laufe(300_000)
        g.e.key_release(ord("z"))
        g.laufe(300_000)
        g.warte_bis(lambda: b"login: " in bytes(l1.puffer), 3_000_000_000, was="login: on tty1")
        l1.puffer.clear()
        l1.sende(b"root\r")
        g.warte_bis(lambda: b"# " in bytes(l1.puffer), 3_000_000_000, was="shell prompt on tty1")
        l1.puffer.clear()
        l1.sende(b"/bin/cat /etc/ttys\r")
        g.warte_bis(lambda: b"12tty1" in bytes(l1.puffer), 3_000_000_000, was="cat /etc/ttys on tty1")
        assert g.e.mem_read(m["DCB7"] + 22) & 4 == 0, "no block mode with the original kernel"
        assert "MUTOS-PLUS" not in g.bild().split("mem = ")[1].split("\n")[0], g.bild()
    finally:
        g.ende()


@gast
def test_zehn_bytes_kommen_ohne_weitere_eingabe_an(tmp_path):
    """Capability-3 kernel, raw mode: 10 characters (less than one block of 64) reach the reader at once, without further input: they are echoed back
    (tty in raw mode with echo, `cat >/dev/null` as reader)."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_burst as SB
    import seriell_lauf as S
    daten = b"0123456789"
    try:
        erg = SB.echo_pruefen(str(tmp_path / "e"), _kern3(), daten, [0, 1])
    except S.Fehlt as e:
        pytest.skip(str(e))
    for li, (ok, got) in erg.items():
        assert ok, (li, got)


@gast
def test_datei_64k_beide_richtungen_8n1_rtscts(tmp_path):
    """64 KB with all 256 byte values over tty1 (X6), 8N1 + RTS/CTS, raw mode, bit-identical in both directions (guest -> host: host compares; host -> guest: dd to files, `cmp`
    on the guest; the host honours RTS).  About 10 minutes of wall clock."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_datei as D
    import seriell_lauf as S
    com = D.com_8n1((pfade.pfad("mutos_io", "cpa", "m8kboot.com")).read_bytes())
    try:
        erg = D.uebertragen(str(tmp_path / "d"), _kern3(), com)
    except S.Fehlt as e:
        pytest.skip(str(e))
    assert erg["tx_ok"], erg
    assert erg["rx_ok"], erg
    print("throughput guest->host %.0f B/s, host->guest %.0f B/s (dd bs=1 bound)" % (65536 / (erg["tx_zyklen"] / 2457600), 65536 / (erg["rx_zyklen"] / 2457600)))
