"""Plan 50 R3: the conversion digits <-> seconds of the plus kernel (kernel/c/main.c) and the switch in the loader.

Host: the block between the markers "RTC CONVERSION" of main.c is compiled with the host cc (long = int = 32 bits; the guest
compiler is covered by test_plus_rtc_kern.py) and compared with the calendar of Python; the shipped M8KBOOT.COM has the
clock switched off.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import datetime
import random
import shutil
import subprocess

import pytest

EPOCHE = datetime.datetime(1970, 1, 1)

HAUPT = r"""
#include <stdio.h>
int main()
{
	char z[13];
	int a[12], i, t;
	char was;

	while (scanf(" %c", &was) == 1) {
		if (was == 's') {
			for (i = 0; i < 12; i++) {
				scanf("%d", &a[i]);
				z[i] = a[i];
			}
			printf("%d\n", (int)rtcsecs(z));
		} else {
			scanf("%d", &t);
			rtcdigs(t, z);
			for (i = 0; i < 13; i++)
				printf("%d ", z[i]);
			printf("\n");
		}
	}
	return 0;
}
"""


@pytest.fixture(scope="module")
def prog(tmp_path_factory):
    cc = shutil.which("gcc") or shutil.which("cc")
    if not cc:
        pytest.skip("no host C compiler")
    q = pfade.pfad("kernel", "c", "main.c").read_text(encoding="ascii")
    block = q[q.index("/* RTC CONVERSION BEGIN"):q.index("/* RTC CONVERSION END */")]
    d = tmp_path_factory.mktemp("rtc")
    c = d / "conv.c"
    c.write_text("#define long int\n" + block + "#undef long\n" + HAUPT)
    r = subprocess.run([cc, "-std=gnu89", "-fsigned-char", "-w", "-o", str(d / "conv"), str(c)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

    def lauf(zeilen):
        e = subprocess.run([str(d / "conv")], input="".join(z + "\n" for z in zeilen), capture_output=True, text=True, check=True)
        return e.stdout.split("\n")[:len(zeilen)]
    return lauf


def ziffern(t):
    z = []
    for v in (t.second, t.minute, t.hour, t.day, t.month, t.year % 100):
        z += [v % 10, v // 10]
    return z


def sek(t):
    return int((t - EPOCHE).total_seconds())


FEST = [datetime.datetime(*a) for a in (
    (1970, 1, 1), (1970, 12, 31, 23, 59, 59), (1972, 2, 29, 12), (1987, 1, 1), (1999, 12, 31, 23, 59, 59), (2000, 1, 1),
    (2000, 2, 28, 23, 59, 59), (2000, 2, 29), (2000, 3, 1), (2001, 3, 4, 5, 6, 7), (2026, 12, 22, 13, 14, 15),
    (2036, 2, 29, 23, 59, 59), (2037, 12, 31, 23, 59, 59))]


def alle_zeiten():
    r = random.Random(50)
    ende = sek(datetime.datetime(2037, 12, 31, 23, 59, 59))
    # every first and last day of a month, plus random moments
    monate = [datetime.datetime(y, m, 1) for y in range(1970, 2038) for m in range(1, 13)]
    return FEST + monate + [m - datetime.timedelta(seconds=1) for m in monate[1:]] + [EPOCHE + datetime.timedelta(seconds=r.randrange(ende))
                                                                                     for _ in range(3000)]


def test_sekunden_aus_ziffern(prog):
    """Years 70..99 are 19yy, 00..37 are 20yy."""
    zeiten = alle_zeiten()
    aus = prog(["s " + " ".join(map(str, ziffern(t))) for t in zeiten])
    falsch = [(t, a) for t, a in zip(zeiten, aus) if int(a) != sek(t)]
    assert not falsch, falsch[:5]


def test_ziffern_aus_sekunden(prog):
    zeiten = alle_zeiten()
    aus = prog(["d %d" % sek(t) for t in zeiten])
    for t, a in zip(zeiten, aus):
        assert [int(x) for x in a.split()] == ziffern(t) + [(t.weekday() + 1) % 7], t     # 0 = Sunday


def test_letzte_sekunde_von_time_t(prog):
    t = EPOCHE + datetime.timedelta(seconds=2 ** 31 - 1)            # 2038-01-19: the digits are right, reading rejects year 38
    a = [int(x) for x in prog(["d %d" % (2 ** 31 - 1)])[0].split()]
    assert a[:12] == ziffern(t)


def _mit(basis, stelle, wert):
    z = list(ziffern(basis))
    z[stelle:stelle + len(wert)] = wert
    return z


def test_ungueltig(prog):
    g = datetime.datetime(2001, 3, 4, 5, 6, 7)
    faelle = {
        "digit above 9": _mit(g, 0, [10]), "digit F": _mit(g, 5, [15]), "second 60": _mit(g, 0, [0, 6]), "minute 60": _mit(g, 2, [0, 6]),
        "hour 24": _mit(g, 4, [4, 2]), "12 h mode PM flag": _mit(g, 5, [4]), "day 0": _mit(g, 6, [0, 0]), "day 32": _mit(g, 6, [2, 3]),
        "month 0": _mit(g, 8, [0, 0]), "month 13": _mit(g, 8, [3, 1]), "year 38": _mit(g, 10, [8, 3]), "year 69": _mit(g, 10, [9, 6]),
        "29 Feb 2001": _mit(g, 6, [9, 2, 2, 0]), "31 April": _mit(g, 6, [1, 3, 4, 0]), "all F": [15] * 12,
    }
    aus = prog(["s " + " ".join(map(str, z)) for z in faelle.values()])
    assert {n: int(a) for n, a in zip(faelle, aus)} == {n: -1 for n in faelle}


def test_lader_schaltet_die_uhr_aus():
    """The checked-in M8KBOOT.COM: byte 51 of the patch block (flags) is 0."""
    com = pfade.pfad("mutos_io", "cpa", "m8kboot.com").read_bytes()
    i = com.index(b"M8KCFG")
    assert com[i + 51] == 0 and sum(com[i:i + 128]) % 256 == 0
