"""Plan 65 L3: terminals on tty1 (V.24, X6) and tty2 (IFSS, X5), both with a getty; /dev/tty2 on the root disk.

Fast / DiskTool only: the change of the root disk tree (tools/disks/wurzel_tty2.py) and the disk built from it.
Guest (`gast`, K1520_PLUS_KERNEL, emulator project with the Python binding): after the single-user session ends, init starts a getty on the console, tty1 and tty2;
login and a work test on all three lines at the same time (Telnet clients on the emulator lines X6 and X5), the printer still prints.
Red without the change: with the root disk of the emulator project there is no /dev/tty2 and no getty line for it, so X5 stays silent.
"""
import os
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))

gast = pytest.mark.gast
QUELLE = "a5120_mutos8000_root_mfm.hfe"


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    return open(datei, "rb").read()


def _tool():
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import wurzel_tty2
    return emu, wurzel_tty2


# ------------------------------------------------------------------------------------------------------------------------- fast

def test_anpassen_baum(tmp_path):
    """The change of the tree: dev/tty2 in the side sheet (copy of tty1 with rdev 0,2), `12tty2` in etc/ttys; a second call changes nothing."""
    import wurzel_tty2
    (tmp_path / "etc").mkdir()
    (tmp_path / "etc" / "ttys").write_bytes(b"1wconsole\n12tty1\n")
    (tmp_path / wurzel_tty2.BEIBLATT).write_text("# head\ndev/tty art=c mode=0020666 rdev=1,0\ndev/tty1 art=c mode=0020622 uid=0 gid=0 nlink=1 inode=60 rdev=0,1\n"
                                                 "etc/ttys art=- mode=0100664\n")
    wurzel_tty2.anpassen(str(tmp_path))
    blatt = (tmp_path / wurzel_tty2.BEIBLATT).read_text().splitlines()
    zeile = [z for z in blatt if z.startswith("dev/tty2 ")]
    assert len(zeile) == 1 and "rdev=0,2" in zeile[0] and "art=c" in zeile[0] and "mode=0020622" in zeile[0] and "rdev=0,1" not in zeile[0]
    assert blatt.index(zeile[0]) == blatt.index(next(z for z in blatt if z.startswith("dev/tty1 "))) + 1
    assert (tmp_path / "etc" / "ttys").read_bytes() == b"1wconsole\n12tty1\n12tty2\n"
    vorher = ((tmp_path / wurzel_tty2.BEIBLATT).read_text(), (tmp_path / "etc" / "ttys").read_bytes())
    wurzel_tty2.anpassen(str(tmp_path))
    assert ((tmp_path / wurzel_tty2.BEIBLATT).read_text(), (tmp_path / "etc" / "ttys").read_bytes()) == vorher


def test_wurzel_mit_tty2_gebaut(tmp_path):
    """The root disk built from the one of the emulator project: /dev/tty2 is a character device 0,2, /etc/ttys has the three lines, everything else is as before
    (same entries, `check --full` clean)."""
    emu, w = _tool()
    quelle = emu.mutos_disk(QUELLE)
    if not os.path.isfile(quelle):
        pytest.skip("source root disk missing")
    ziel = str(tmp_path / "root_tty2.hfe")
    w.patch(quelle, ziel)
    alt = {z.split()[-1]: z for z in w.disktool("ls", quelle, "-l").splitlines() if z[:1] in "-dcb"}
    neu = {z.split()[-1]: z for z in w.disktool("ls", ziel, "-l").splitlines() if z[:1] in "-dcb"}
    assert set(neu) - set(alt) == {"dev/tty2"} and set(alt) <= set(neu)
    assert neu["dev/tty2"].startswith("crw--w--w-") and " 0,2 " in neu["dev/tty2"]
    for n in alt:
        if n != "etc/ttys" and not alt[n].startswith("d"):
            assert alt[n].split()[:8] == neu[n].split()[:8], n          # mode, links, owner, size (or device numbers) and time stamp of every entry stay
    w.disktool("get", ziel, "etc/ttys", "--to", str(tmp_path / "t"))
    assert (tmp_path / "t" / "etc" / "ttys").read_bytes() == b"1wconsole\n12tty1\n12tty2\n"
    assert "ohne Befund" in w.disktool("check", ziel, "--full")


def test_wega_wurzel_mit_tty2(tmp_path):
    """The format 1 root (bau_wurzel_wega.py --tty2) has the node and the line too; without the flag it is unchanged."""
    emu, w = _tool()
    import bau_wurzel_wega as wega
    quelle = emu.mutos_disk(QUELLE)
    if not os.path.isfile(quelle):
        pytest.skip("source root disk missing")
    mit = wega.bauen(quelle, str(tmp_path / "mit.img"), ausgabe=lambda *a: None, tty2=True)
    ohne = wega.bauen(quelle, str(tmp_path / "ohne.img"), ausgabe=lambda *a: None)
    assert " 0,2 " in w.disktool("ls", mit, "-l") and " 0,2 " not in w.disktool("ls", ohne, "-l")


# ------------------------------------------------------------------------------------------------------------------------- guest

def _anmeldung(g, leitungen, console=True):
    """Single-user session ends (^Z) -> init starts the getty processes: wait for `login: ` on every line in `leitungen`."""
    g.tippe("root\r")
    g.laufe(80_000_000)
    g.e.key_press(ord("z"), False, True)
    g.laufe(300_000)
    g.e.key_release(ord("z"))
    g.laufe(300_000)
    return g.warte_bis(lambda: all(b"login: " in bytes(l.puffer) for l in leitungen), 3_000_000_000, was="login: on the lines")


@gast
def test_login_und_arbeit_auf_drei_leitungen_zugleich(tmp_path):
    """Console, tty1 (X6) and tty2 (X5): login as root on all three at the same time, one work test each (listing of /dev and /etc/ttys), the printer prints."""
    emu, w = _tool()
    import seriell_lauf as S
    quelle = emu.mutos_disk(QUELLE)
    if not os.path.isfile(quelle):
        pytest.skip("source root disk missing")
    wurzel = w.patch(quelle, str(tmp_path / "root_tty2.hfe"))
    try:
        g = S.Gast(str(tmp_path / "g"), _kern(), {"x": b"x\n"}, wurzel=wurzel, drucker=True)
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    l1, l2, lp = g.leitung(0), g.leitung(1), g.leitung(2)
    try:
        _anmeldung(g, (l1, l2))
        arbeit = b"/bin/ls /dev;/bin/cat /etc/ttys\r"      # short: a long line typed into a serial line overflows the ring of mutoscpa (40 characters), see doc/plus/seriell.md 2.3
        for l in (l1, l2):
            l.puffer.clear()
            l.sende(b"root\r")
        g.warte_bis(lambda: all(b"# " in bytes(l.puffer) for l in (l1, l2)), 3_000_000_000, was="shell prompt on both lines")
        # work tests at the same time on both lines and on the console
        for l in (l1, l2):
            l.puffer.clear()
            l.sende(arbeit)
        g.tippe("root\r")
        g.laufe(400_000_000)                       # login, date, prompt on the console (a `# ` on the screen cannot tell the new prompt from the old one)
        g.tippe("/bin/cat /etc/ttys\r")
        try:
            g.warte_bis(lambda: all(b"12tty2" in bytes(l.puffer) for l in (l1, l2)), 6_000_000_000, was="work test on both lines")
        except TimeoutError as e:
            raise AssertionError("%s\nX6: %r\nX5: %r" % (str(e)[:300], bytes(l1.puffer)[-300:], bytes(l2.puffer)[-300:]))
        for l in (l1, l2):
            t = bytes(l.puffer).decode("latin-1")
            assert "tty2" in t and "tty1" in t and "rrk0" in t and "1wconsole" in t and "12tty1" in t, t
        assert "12tty2" in g.bild() or g.warte("12tty2", 600_000_000), g.bild()
        # the printer is not affected
        lp.puffer.clear()
        for l in (l1,):
            l.sende(b"/bin/cat /etc/motd >/dev/lp\r")
        g.laufe(400_000_000)
        lp.lies()
        assert b"MUTOS" in bytes(lp.puffer), bytes(lp.puffer)
        assert "panic" not in g.bild()
    finally:
        g.ende()


@gast
def test_ohne_wurzelpatch_schweigt_tty2(tmp_path):
    """Red without the change: the root disk of the emulator project has neither /dev/tty2 nor a getty line for it, so X5 never shows `login: `
    (tty1 does)."""
    import seriell_lauf as S
    try:
        g = S.Gast(str(tmp_path), _kern(), {"x": b"x\n"})
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    l1, l2 = g.leitung(0), g.leitung(1)
    try:
        _anmeldung(g, (l1,))
        g.laufe(200_000_000)
        assert b"login: " in bytes(l1.puffer) and b"login: " not in bytes(l2.puffer), (bytes(l1.puffer), bytes(l2.puffer))
    finally:
        g.ende()


@gast
def test_seitenanhalt_nach_24_zeilen_und_stty_length_0(tmp_path):
    """Plan 65 finding 2 (seriell.md 2.3): the output that "stalls after ~1000 bytes" is the page stop of the MUTOS tty driver, not a lost interrupt.

    getty applies the table of /etc/ttys (`2` = 80x24, `w` = 64x16): after `length` lines the driver waits for a key, which it swallows (XPAGE1, ttyinput).
    tty1 (length 24): the output of `ls -l /dev;cat /etc/ttys` (more than 24 lines) stops short of its last lines and the prompt until a key is sent.
    tty2 with `stty length 0`: the same command arrives completely, including the prompt, without further input.
    Red against the earlier explanation (a lost Tx interrupt): then `length 0` would not help."""
    emu, w = _tool()
    import seriell_lauf as S
    quelle = emu.mutos_disk(QUELLE)
    if not os.path.isfile(quelle):
        pytest.skip("source root disk missing")
    wurzel = w.patch(quelle, str(tmp_path / "root_tty2.hfe"))
    try:
        g = S.Gast(str(tmp_path / "g"), _kern(), {"x": b"x\n"}, wurzel=wurzel)
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    l1, l2 = g.leitung(0), g.leitung(1)
    lang = b"/bin/ls -l /dev;/bin/cat /etc/ttys\r"
    try:
        _anmeldung(g, (l1, l2))
        for l in (l1, l2):
            l.puffer.clear()
            l.sende(b"root\r")
        g.warte_bis(lambda: all(b"# " in bytes(l.puffer) for l in (l1, l2)), 3_000_000_000, was="shell prompt on both lines")
        l2.puffer.clear()
        l2.sende(b"/bin/stty length 0\r")
        g.warte_bis(lambda: bytes(l2.puffer).count(b"# ") >= 1 and b"stty" in bytes(l2.puffer), 1_000_000_000, was="stty length 0 on tty2")
        g.laufe(100_000_000)
        for l in (l1, l2):
            l.puffer.clear()
            l.sende(lang)
        # tty2 (no page stop): everything including the prompt
        g.warte_bis(lambda: b"12tty2" in bytes(l2.puffer) and bytes(l2.puffer).rstrip().endswith(b"#"), 6_000_000_000, was="complete output on tty2")
        g.laufe(1_000_000_000)
        t1 = bytes(l1.puffer)
        # tty1 (length 24): stopped before the end, no prompt, until a key arrives
        assert b"12tty1" in t1 or b"1wconsole" in t1 or b"tty1" in t1, t1[-200:]
        assert b"12tty2" not in t1 and not t1.rstrip().endswith(b"#"), t1[-200:]
        l1.sende(b"x")
        g.warte_bis(lambda: b"12tty2" in bytes(l1.puffer) and bytes(l1.puffer).rstrip().endswith(b"#"), 3_000_000_000, was="output of tty1 continues after a key")
        assert not bytes(l1.puffer).rstrip().endswith(b"x#") and b"x" not in bytes(l1.puffer)[len(t1):].replace(b"/bin", b"").replace(b"tty", b"")[:3], bytes(l1.puffer)[len(t1):]
    finally:
        g.ende()
