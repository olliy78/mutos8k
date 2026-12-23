"""Guard for plan 54a K6.1: the mutos-plus kernel takes the block limit per unit from the table at EB80H (rkblks, kernel/c/rk.c).

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL=<mutos_1216 built by tools/plus/gastbau.py>:
(a) table signature cleared by the debugger before the U8001 starts: work tests pass, block 608 -> ENXIO on every unit;
(b) patch block with format 1 on unit 3 (1440 blocks): blocks 1000 and 1439 reach the mailbox, block 1440 -> ENXIO, unit 2 stays
    at 608.  Unit 3 is also the 26 x 128 source disk /mnt, which mutoscpa refuses for format 1 (K6.2): the debugger sets the format
    byte of mutoscpa back to 0, so the blocks behind the end of that disk give EIO (real format 1 disks: test_plus_cpa_k62.py);
(c) the marker "M8KCFG1\\0" is in the kernel image.
The raw device is read by a small program (errno is the measured value); the block numbers are watched at the mailbox (mb_blk = disk mailbox + 10, seg0karte.postfach()).
The order 400, 607 once hung in the BIOS (lamp answer of the keyboard taken away by mutoscpa, doc/plus/gastbau.md 9; guard:
test_plus_cpa_lampe.py).
"""
import os
import re

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_lader import _com, _need

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import seg0karte  # noqa: E402

gast = pytest.mark.gast
ENXIO, EIO = 6, 5

PROBE_C = """extern int errno;
long atol();
long lseek();
int buf[256];

main(argc, argv)
char **argv;
{
	int fd, n;
	long blk;

	fd = open(argv[1], 0);
	blk = atol(argv[2]);
	lseek(fd, blk << 9, 0);
	errno = 0;
	n = read(fd, buf, 512);
	printf("fd=%d n=%d errno=%d\\n", fd, n, errno);
}
"""


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    with open(datei, "rb") as f:
        return f.read()


def test_marke_im_kernel():
    """(c) the loader (K9.3) reads the identification string at the fixed address 023EH; the old markers are gone."""
    k = _kern()
    assert k[0x23E:0x23E + 11] == b"MUTOS-PLUS " and re.fullmatch(rb"MUTOS-PLUS [0-9.]+ [1-9]\0+", k[0x23E:0x23E + 24])
    assert b"M8KCFG1" not in k and b"M8KCFG2" not in k


def _lauf(tmp_path, monkeypatch, proben, com=None, loeschen=False, tests=(), u880_format0=False):
    """Boot over CP/A, run `tests` (gastbau.TESTS entries) and then one probe per (unit, block).
    -> ({(unit, block): (n, errno)}, set of block numbers seen in the mailbox during the probes, outputs)."""
    arbeit = str(tmp_path)
    blk_adr = seg0karte.postfach(_kern())[0] + 10      # mb_blk (long) of the disk mailbox
    null = os.path.join(arbeit, "null4.bin")
    with open(null, "wb") as f:
        f.write(bytes(4))
    with open(os.path.join(arbeit, "null1.bin"), "wb") as f:
        f.write(bytes([1]))      # disk type 1 (plan 54c: there is no type 0)
    original = cpa_lauf.skript

    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = original(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        if loeschen:        # the loader has written the table, the U8001 is still in reset (control mask)
            i = z.index('gscreen "ready (r)" 300000000') + 1
            z[i:i] = ["load %s em:EB80" % null, "d em:EB80 8"]
        if u880_format0:    # mutoscpa only: unit 3 type 1 (CFGTAB+8), the kernel table keeps 1440 blocks
            i = z.index('gscreen "ready (r)" 300000000') + 1
            adr = cpa_disk._build().marken()["CFGTAB"] + 8
            z[i:i] = ["load %s 0x%04X" % (os.path.join(arbeit, "null1.bin"), adr), "d 0x%04X 1" % adr]
        i = next(k for k, ln in enumerate(z) if ln.startswith("keys /tmp/rkp\\s"))
        z[i:i] = ["wpa em:%04X..%04X" % (blk_adr, blk_adr + 3)]
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "skript", skript)
    import gastbau
    quellen = gastbau.testdateien(arbeit)
    quellen["rkp.c"] = PROBE_C
    befehle = [b for _, b in tests] + ["cc -o /tmp/rkp rkp.c >/tmp/cc.log 2>&1"]
    befehle += ["/tmp/rkp /dev/rrk%d %d >/tmp/r%d 2>&1" % (u, b, k) for k, (u, b) in enumerate(proben)]
    platte = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=com)
    rueck = [n for n, _ in tests] + ["cc.log"] + ["r%d" % k for k in range(len(proben))]
    erg = cpa_lauf.gast_befehle(os.path.join(arbeit, "boot"), quellen, befehle, rueck, boot_hfe=platte, schirm=True,
                                ausfuehrbar=["ps", "pstat"], frist=4_000_000_000, wanduhr=1500)      # a hang must fail the test, not block it
    werte = {}
    for k, p in enumerate(proben):
        t = (erg["r%d" % k] or b"").decode("latin-1")
        m = re.search(r"fd=(\d+) n=(-?\d+) errno=(\d+)", t)
        assert m, (p, t, erg["cc.log"])
        werte[p] = (int(m.group(2)), int(m.group(3)))
    with open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace") as f:
        log = f.read()
    # mb_blk: long, big endian, the four bytes at the mailbox + 10; one request writes the four bytes in ascending order
    bytes_ = [(int(m.group(1), 16), int(m.group(2), 16))
              for m in re.finditer(r"^\[wp16\] .* WR .*?em:0?(%04X|%04X|%04X|%04X)\)?=([0-9A-F]{2}).*U8001" % tuple(range(blk_adr, blk_adr + 4)), log, re.M)]
    bloecke = set()
    for i in range(len(bytes_) - 3):
        if [a for a, _ in bytes_[i:i + 4]] == list(range(blk_adr, blk_adr + 4)):
            bloecke.add(int.from_bytes(bytes(v for _, v in bytes_[i:i + 4]), "big"))
    print("probes (n, errno):", werte)
    print("mailbox blocks >= 608 during the probes:", sorted(b for b in bloecke if b >= 608))
    assert bloecke, "watchpoint on mb_blk saw nothing"
    return werte, bloecke, erg, log


@gast
def test_ohne_tabelle(tmp_path, monkeypatch):
    """(a) no valid table: the old limit 608 on every unit, the system works as before."""
    _need()
    _kern()
    import gastbau
    proben = [(2, 400), (2, 607), (0, 608), (1, 608), (2, 608), (3, 608)]
    werte, bloecke, erg, log = _lauf(tmp_path, monkeypatch, proben, loeschen=True, tests=gastbau.TESTS)
    assert re.search(r"EB80:?\s+00 00 00 00 01 08", log), "table signature not cleared"
    assert gastbau.auswerten(erg), "work tests failed"
    assert werte[(2, 400)] == (512, 0)
    assert werte[(2, 607)] == (-1, EIO), "inside the kernel limit; the 26 x 128 disk ends before (U880 error)"
    for u in range(4):
        assert werte[(u, 608)] == (-1, ENXIO), u
    assert 607 in bloecke and not [b for b in bloecke if b >= 608]


@gast
def test_mit_tabelle_format1(tmp_path, monkeypatch):
    """(b) unit 3 has 1440 blocks: the kernel passes them on to the U880 side."""
    _need()
    _kern()
    proben = [(2, 400), (2, 607), (2, 608), (3, 1000), (3, 1439), (3, 1440)]
    werte, bloecke, _, _ = _lauf(tmp_path, monkeypatch, proben, com=_konfig((1, 1, 1, 3), (0xFF,) * 4), u880_format0=True)
    assert werte[(2, 400)] == (512, 0)
    assert werte[(2, 607)] == (-1, EIO), "inside the kernel limit; the 26 x 128 disk ends before (U880 error)"
    assert werte[(2, 608)] == (-1, ENXIO)
    assert werte[(3, 1000)] == (-1, EIO), "not rejected by the kernel; behind the end of the 26 x 128 disk"
    assert werte[(3, 1439)] == (-1, EIO)
    assert werte[(3, 1440)] == (-1, ENXIO)
    assert {1000, 1439} <= bloecke
    assert not {608, 1440} & bloecke
