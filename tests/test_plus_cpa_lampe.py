"""Guard: the keyboard poll of mutoscpa respects the lamp lock of the CP/A BIOS (doc/plus/gastbau.md 9).

BIOS `lampen` (used by the BEL of every disk error message and by BEL on the console) sends a command to the K7637 keyboard
and waits without limit for the answer.  A BIOS CONST of the 50 Hz ISR of mutoscpa in that window took the answer away: READ
of block 607 (behind the end of the 26 x 128 disk) did not return.  That race is rare, so the guard does not wait for it but
watches the lock itself: a tick must meet the locked keyboard (else the run proves nothing) and no tick may call CONST then.

Guest (`gast`), over CP/A, original kernel (its limit is 608, block 607 is allowed): blocks 400, 607, 607, 607 of /dev/rrk2,
then 60 BEL characters.  A hang ends the test through the wall-clock limit of the emulator run.
"""
import os
import re

import pytest

from test_plus_cpa_k61 import EIO, PROBE_C
from test_plus_cpa_lader import _need

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402

gast = pytest.mark.gast

BEL_C = """main()
{
	int i;

	for (i = 0; i < 60; i++)
		write(1, "\\007", 1);
	printf("bel done\\n");
}
"""


def _lauf(arbeit, monkeypatch, io_quelle=None):
    """-> (results of the four probes, ticks with locked keyboard, CONST calls of the ISR with locked keyboard, outputs)."""
    import gastbau
    build = cpa_disk._build()
    platte = cpa_disk.bootdiskette(arbeit, io_quelle=io_quelle)
    with open(os.path.join(arbeit, "wb", "build", "bios.prn"), errors="replace") as f:
        sperre = int(re.search(r"^\s*([0-9A-F]{4})\s.*\bintkbd:", f.read(), re.M).group(1), 16)
    m = build.marken(io_quelle)
    tb = m["TASTE_BIOS"]
    img = build.abbild(io_quelle)
    ruf = img.index(bytes([0xCD, m["B_CONST"] & 0xFF, m["B_CONST"] >> 8]), tb - 0x9000) + 0x9000   # CALL B_CONST in TASTE_BIOS
    assert ruf - tb < 16
    original = cpa_lauf.skript

    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = original(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        i = next(k for k, ln in enumerate(z) if ln.startswith("keys /tmp/rkp\\s"))
        z[i:i] = ["logpoint 0x%04X if [0x%04X]==0x21" % (adr, sperre) for adr in (tb, ruf)]
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "skript", skript)
    quellen = gastbau.testdateien(arbeit)
    quellen["rkp.c"] = PROBE_C
    quellen["bel.c"] = BEL_C
    bloecke = (400, 607, 607, 607)
    befehle = ["cc -o /tmp/rkp rkp.c >/tmp/cc.log 2>&1", "cc -o /tmp/bel bel.c >>/tmp/cc.log 2>&1"]
    befehle += ["/tmp/rkp /dev/rrk2 %d >/tmp/r%d 2>&1" % (b, k) for k, b in enumerate(bloecke)]
    befehle += ["/tmp/bel"]
    rueck = ["cc.log"] + ["r%d" % k for k in range(len(bloecke))]
    erg = cpa_lauf.gast_befehle(os.path.join(arbeit, "boot"), quellen, befehle, rueck, boot_hfe=platte, schirm=True,
                                frist=1_500_000_000, wanduhr=900)
    werte = []
    for k in range(len(bloecke)):
        t = (erg["r%d" % k] or b"").decode("latin-1")
        r = re.search(r"n=(-?\d+) errno=(\d+)", t)
        assert r, (k, t, erg["cc.log"])
        werte.append((int(r.group(1)), int(r.group(2))))
    with open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace") as f:
        log = f.read()
    treffer = [len(re.findall(r"^\[lp\] c\d+\s+%04X:" % adr, log, re.M)) for adr in (tb, ruf)]
    print("probes (n, errno):", werte, " ticks with locked keyboard:", treffer[0], " CONST calls then:", treffer[1])
    return werte, treffer[0], treffer[1], log


@gast
def test_tastatursperre_beim_plattenfehler(tmp_path, monkeypatch):
    _need()
    werte, gesperrt, rufe, log = _lauf(str(tmp_path), monkeypatch)
    assert werte == [(512, 0)] + [(-1, EIO)] * 3
    assert "bel done" in log
    assert gesperrt > 0, "no tick met the locked keyboard: the run proves nothing"
    assert rufe == 0, "BIOS CONST called while the BIOS waits for the keyboard"
