"""Plan 53 B2a: `basisbau.py libc` -- libc.a with the fixed sbrk member.
Host: the archive writer replaces exactly one member (order, headers, other members untouched).
Guest (`gast`): ksbrk.c linked WITHOUT sbrk.s, only against the usr-disk copy that holds libc_sbrk.a, shows ENOMEM; with the shipped libc it does not."""
import os
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import basisbau as B   # noqa: E402
import objformat as O  # noqa: E402
from test_plus_sbrk import grows_by_36864  # noqa: E402

KSBRK_C = os.path.join(str(PROJECT_ROOT), "tests", "data", "speichermangel", "ksbrk.c")


def _archiv():
    ms = [O.Mitglied(b"a.o", 100, 1, 2, 0o644, b"AAA", b"\0"),
          O.Mitglied(b"sbrk.o", 101, 3, 4, 0o644, b"S" * 10, b""),
          O.Mitglied(b"z.o", 102, 5, 6, 0o644, b"ZZ", b"")]
    return O.Archiv(ms).schreiben()


def test_libc_ersetzen_aendert_nur_das_eine_mitglied():
    alt = _archiv()
    neu = B.libc_ersetzen(alt, b"sbrk.o", b"N" * 7)          # odd size -> pad byte
    assert B.libc_unterschied(alt, neu) == ["sbrk.o"]
    a, n = O.Archiv.lesen(alt).mitglieder, O.Archiv.lesen(neu).mitglieder
    assert [m.name for m in n] == [m.name for m in a]
    assert n[1].daten == b"N" * 7 and n[1].pad == b"\0"
    assert (n[1].datum, n[1].uid, n[1].gid, n[1].mode) == (101, 3, 4, 0o644)
    assert n[0].daten == a[0].daten and n[2].daten == a[2].daten
    assert B.libc_ersetzen(neu, b"sbrk.o", b"S" * 10) == alt  # round trip


def test_libc_ersetzen_verlangt_genau_ein_mitglied():
    with pytest.raises(ValueError):
        B.libc_ersetzen(_archiv(), b"fehlt.o", b"x")


@pytest.mark.gast
def test_sbrk_enomem_nur_ueber_libc_a(tmp_path):
    import uspace as U
    import gast_as
    try:
        U.pruefe()
    except U.Fehlt as e:
        pytest.skip("missing: %s" % e)
    ar = os.environ.get("SBRK_ARBEIT") or str(tmp_path)
    libc = os.path.join(ar, "libc", "libc_sbrk.a")
    if not os.path.isfile(libc):
        assert B.main(["libc", "--arbeit", ar]) == 0
    q = {"ksbrk.c": open(KSBRK_C, encoding="latin-1").read()}
    cc = "cd /tmp;cc -s -o ksbrk /mnt/ksbrk.c >/tmp/cc.err 2>&1;cd /mnt"
    bef = [cc, "cd /tmp;/tmp/ksbrk >/tmp/out 2>&1;cd /mnt"]
    orig = gast_as.disk
    try:
        res = {}
        for mit in (False, True):
            usr = os.path.join(ar, "usr_test_%d.hfe" % mit)
            if mit:
                B.usr_mit_c2(usr, None, libc)
                B.umleiten(usr)
            r = gast_as.gast_befehle(os.path.join(ar, "t%d" % mit), q, bef, ["out", "cc.err"], frist=6_000_000_000)
            res[mit] = (r.get("out") or b"").decode("latin-1").replace("\r", "")
            gast_as.disk = orig
    finally:
        gast_as.disk = orig
    assert "wrap_up: -1 errno=12 break_unchanged" not in res[False]          # shipped libc: red
    assert "plain: ok" in res[True]
    assert "wrap_up: -1 errno=12 break_unchanged" in res[True]
    assert grows_by_36864(res[True]), res[True]       # plan 71 E3a, see test_plus_sbrk.py
