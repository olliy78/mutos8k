"""Plan 50 R2: the clock request of mutoscpa (class 3 unit 1) on the U880 side, without a MUTOS kernel.

A small Z8001 program is loaded by M8KBOOT in place of MUTOS.SYS.  It sends a list of 14-byte mailbox messages (request
without interrupt: bit 7 of the direction byte, then poll of the status byte) exactly as the kernel does, one after the
other, and leaves messages and digit buffers in EM segment 0.  The RTC of the emulator is read back independently of
mutoscpa with the debugger command `gide`.

Guest (`gast`): (a) read = emulator time, set + read back, refused requests leave the clock alone; (b) card at another
base (port D5H free, the bus reads FFH): read and set are answered with the status "no clock" at once.
"""
import pfade  # noqa: F401  plan 66
import datetime
import os
import re
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import cpa  # noqa: E402
import cpa_disk  # noqa: E402
import emu  # noqa: E402
import gast_as  # noqa: E402

gast = pytest.mark.gast

TAB, MSG, BUF, ENDE, SATZ = 0x0200, 0x0300, 0x0400, 0x0FFE, 16

PROGRAMM = """\
\tORG %0000
\tDW 0,%4000,0,%0100
\tORG %0100
\tld\tr15,#%1000
\tld\tr0,#%8800
\tldctl\trefresh,r0
\tclr\t%0006
\tld\tr0,#%00C7
\tout\t%0080,r0
\tmset
\tld\tr2,#%0200
next:\tld\tr3,@r2
\ttest\tr3
\tjr\tz,done
w6:\ttest\t%0006
\tjr\tnz,w6
\tld\t%0006,r3
\tld\tr6,#%00D7
\tout\t%0080,r6
\tnop
\tld\tr6,#%00C7
\tout\t%0080,r6
\tinc\tr3,#3
ws:\tldb\trl0,@r3
\ttestb\trl0
\tjr\tz,ws
\tinc\tr2,#2
\tjr\tnext
done:\tld\t%0FFE,#%55AA
h:\tjr\th
"""


def ziffern(t, wochentag=None):
    """datetime -> the digits S1 S10 MI1 MI10 H1 H10 D1 D10 MO1 MO10 Y1 Y10 [weekday, 0 = Sunday]."""
    z = []
    for v in (t.second, t.minute, t.hour, t.day, t.month, t.year % 100):
        z += [v % 10, v // 10]
    if wochentag is not None:
        z.append(wochentag)
    return bytes(z)


def zeit(z):
    v = [z[i] + 10 * z[i + 1] for i in range(0, 12, 2)]
    jahr = v[5] + (1900 if v[5] >= 70 else 2000)
    return datetime.datetime(jahr, v[4], v[3], v[2], v[1], v[0])


STELLZEIT = datetime.datetime(2001, 3, 4, 5, 6, 7)          # a Sunday
FALSCHE_ZIFFER = ziffern(STELLZEIT)[:4] + bytes([10]) + ziffern(STELLZEIT)[5:]

# (name, direction, count, content of the buffer before)
AUFTRAEGE = [
    ("lesen", 0, 12, b""),
    ("stellen", 1, 13, ziffern(STELLZEIT, 0)),
    ("zurueck", 0, 12, b""),
    ("richtung", 2, 12, b""),
    ("zaehlung", 0, 11, b""),
    ("zaehlung14", 1, 14, ziffern(STELLZEIT, 0) + b"\0"),
    ("ziffer", 1, 12, FALSCHE_ZIFFER),
]


def abbild(tmp):
    """-> MUTOS.SYS of the probe: the program, the message table, messages and buffers (4 KB)."""
    s, o = os.path.join(tmp, "p.s"), os.path.join(tmp, "p.bin")
    open(s, "w").write(PROGRAMM)
    r = emu.tool("z8kasm", "-o", o, s, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    b = bytearray(4096)
    code = open(o, "rb").read()
    b[:len(code)] = code
    for i, (_, richtung, anzahl, inhalt) in enumerate(AUFTRAEGE):
        m, p = MSG + i * SATZ, BUF + i * SATZ
        b[TAB + 2 * i:TAB + 2 * i + 2] = m.to_bytes(2, "big")
        b[m:m + 14] = bytes([6, 1, 0x80 | richtung, 0, 0, 0]) + p.to_bytes(2, "big") + anzahl.to_bytes(2, "big") + bytes(4)
        b[p:p + SATZ] = (inhalt or b"\xEE" * anzahl).ljust(SATZ, b"\xEE")
    return bytes(b)


def lauf(arbeit, basis="0xD0"):
    """Boot CP/A, M8KBOOT with the probe as kernel, `r` in the mask.  -> (EM segment 0, texts of `gide` before and after)."""
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    boot = cpa_disk.bootdiskette(arbeit, kernel=abbild(arbeit))
    wurzel = os.path.join(arbeit, "root.hfe")
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["root.hfe"]), wurzel)
    platte = os.path.join(arbeit, "platte.img.gz")
    shutil.copyfile(cpa.GIDE_PLATTE, platte)
    em = os.path.join(arbeit, "em.bin")
    z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000', "eject C", "mount C " + wurzel,
         "gide", "keys r", "g 100000000", "gide", "save %s em:0 4096" % em, "screen", "q"]
    skript = os.path.join(arbeit, "lauf.dbg")
    open(skript, "w").write("\n".join(z) + "\n")
    r = subprocess.run([emu.binary("k1520dbg"), "--em", "em256", "--laderom", "ul4", "--gide=" + basis, "--gide-image", platte,
                        "--laufwerke", cpa_disk.LAUFWERKE, boot, "-x", skript],
                       capture_output=True, text=True, errors="replace", timeout=600, stdin=subprocess.DEVNULL)
    log = r.stdout + r.stderr
    open(os.path.join(arbeit, "lauf.log"), "w").write(log)
    b = open(em, "rb").read()
    assert b[ENDE:ENDE + 2] == b"\x55\xAA", "the probe did not finish (a request hangs): %s" % b[TAB:TAB + 16].hex()
    uhren = [datetime.datetime.strptime(x, "%Y-%m-%d %H:%M:%S") for x in re.findall(r"RTC-72421\s+Uhr (\S+ \S+)", log)]
    assert len(uhren) == 2, log[-3000:]
    return b, uhren


def antwort(em, name):
    """-> (status, count of the message, digit buffer)."""
    i = [a[0] for a in AUFTRAEGE].index(name)
    m, p = MSG + i * SATZ, BUF + i * SATZ
    return em[m + 3], int.from_bytes(em[m + 8:m + 10], "big"), em[p:p + SATZ]


def _need():
    if cpa.fehlt(True):
        pytest.skip("emulator / CP/M tool chain missing")


@gast
def test_uhr_lesen_und_stellen(tmp_path):
    _need()
    em, (vorher, nachher) = lauf(str(tmp_path))
    st, n, z = antwort(em, "lesen")
    assert (st, n) == (1, 12), (st, n)
    assert z[12:] == b"\xEE" * 4, "only 12 bytes written back"
    assert -1 <= (zeit(z) - vorher).total_seconds() <= 45, (zeit(z), vorher)     # 100 M cycles are about 40 s
    st, n, _ = antwort(em, "stellen")
    assert (st, n) == (1, 13), (st, n)
    st, n, z = antwort(em, "zurueck")
    assert (st, n) == (1, 12), (st, n)
    assert 0 <= (zeit(z) - STELLZEIT).total_seconds() <= 3, zeit(z)
    assert 0 <= (nachher - STELLZEIT).total_seconds() <= 60, nachher          # the emulator itself: the clock was set
    for name in ("richtung", "zaehlung", "zaehlung14", "ziffer"):
        st, n, _ = antwort(em, name)
        assert (st, n) == (0xC1, 0), (name, st, n)


@gast
def test_keine_uhr(tmp_path):
    """The card sits at base E0H: port D5H is free, the bus reads FFH.  Every request ends at once, the clock is untouched."""
    _need()
    em, (vorher, nachher) = lauf(str(tmp_path), basis="0xE0")
    for name in ("lesen", "stellen", "zurueck"):
        st, n, z = antwort(em, name)
        assert (st, n) == (0xC2, 0), (name, st, n)
    assert antwort(em, "lesen")[2][:12] == b"\xEE" * 12, "nothing written back without a clock"
    assert 0 <= (nachher - vorher).total_seconds() <= 60, (vorher, nachher)
