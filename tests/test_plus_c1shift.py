"""Plan 64 U6 item 4: c1 `long << constant` with a count of 17..31 (c12.c optim; switch -DC1_NO_SHLFIX = old behaviour).

Host: the source carries the switch.  Guest (`gast`): the program of fpanw.shl_quelle (long shifts by constant and variable counts 1..31, right shifts,
1L << c folded by c1, counts 32/33/40, int shifts by 15/16/17) compiled and run with the fixed c1 (GREEN: all 164 lines as expected) and with the shipped
c1 (RED: exactly the 16 lines Lc 17..31 and E32 differ).
The fixed c1 is built by `python3 -I tools/plus/ffltpr.py c1 --arbeit work/c1shift` (stage2.bin; ~40 min)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
for d in ("tools/plus", "tools/kernel", "tools/userspace"):
    sys.path.insert(0, str(ROOT / d))
import fpanw as F  # noqa: E402

C1_NEU = str(ROOT / "work" / "c1shift" / "c1" / "stage2.bin")
ARB = ROOT / "work" / "c1shift" / "t"


def test_c12_hat_den_schalter():
    t = (pfade.pfad("userspace", "c1", "c12.c")).read_text(encoding="latin-1")
    assert "C1_NO_SHLFIX" in t and t.isascii()


def _lauf(name, c1):
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    for f in (F.KERNEL,) + ((c1,) if c1 else ()):
        if not os.path.isfile(f):
            pytest.skip("%s missing" % f)
    r = F.gast(str(ARB / name), {"shl.c": F.shl_quelle()}, ["cc -o shl shl.c >/tmp/cc.err 2>&1", "shl >/tmp/o.out 2>&1"], ["cc.err", "o.out"],
               c1=c1, libc=None, frist=2_000_000_000)
    assert r["o.out"], "no output (cc.err: %r)" % (r.get("cc.err"),)
    return [z.strip() for z in r["o.out"].decode("latin-1").split("\n") if z.strip()]


@pytest.mark.gast
def test_long_links_schiebung_um_17_bis_31_gruen():
    out = _lauf("neu", C1_NEU)
    assert out == F.shl_erwartet()


@pytest.mark.gast
def test_long_links_schiebung_ausgeliefertes_c1_rot():
    out = _lauf("alt", None)
    soll = F.shl_erwartet()
    assert len(out) == len(soll)
    falsch = sorted(o.split()[0] + o.split()[1] for o, s in zip(out, soll) if o != s)
    assert falsch == sorted("Lc%d" % c for c in range(17, 32)) + ["E3232"] or falsch == sorted(["Lc%d" % c for c in range(17, 32)] + ["E3232"])
