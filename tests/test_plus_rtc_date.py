"""Plan 50 R4: `date` of mutos-plus takes [CC]YYMMDDhhmm[.SS].

Host: the component differs from the original only as stated in its header comment.
Guest (`gast`, emulator project, ~5 min): the plus date.c is built in the guest (cc -O -s) and run next to the original
/bin/date.  Old inputs with years 70..99 give what the original gives; four-digit years, the leap day 2000 and the pivot
(00..69 = 20yy) work; what does not fit into time_t is refused.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import emu  # noqa: E402
import gast_as  # noqa: E402

gast = pytest.mark.gast

# inputs on which V7 is right (years 70..99 or omitted): same output as the original.  The order matters for the short forms.
ALT = ["8703141530", "1530", "141530", "03141531", "8703142400", "8802291200.30", "7001010000", "9912312359.30",
       "8713011200", "8701321200", "8701012500", "8701011260", "8701011200.60", "87010112001x"]
# new inputs -> expected line without the seconds field, or None = "bad conversion"
NEU = [
    ("200002291200", "Tue Feb 29 12:00", "2000"),
    ("0003011200", "Wed Mar  1 12:00", "2000"),
    ("2601011200", "Thu Jan  1 12:00", "2026"),
    ("1530", "Thu Jan  1 15:30", "2026"),                    # year omitted: the current one stays
    ("199912312359", "Fri Dec 31 23:59", "1999"),
    ("203712312359", "Thu Dec 31 23:59", "2037"),
    ("203801190314.07", "Tue Jan 19 03:14", "2038"),
    ("203801190314.08", None, None),
    ("203901010000", None, None),
    ("6901010000", None, None),                              # 2069
    ("196912312359", None, None),
    ("210001010000", None, None),
    ("12001010000", None, None),                             # a century of one digit
    ("0200001010000", None, None),
    ("20xx01010000", None, None),
    ("xx01010000", None, None),
]


def test_nur_date_geaendert():
    """The plus component is the original plus the change of plan 50 R4 (V7 lines of gtime() replaced)."""
    a = pfade.pfad("userspace", "date", "date.c", system="mutos8000").read_text(encoding="ascii")
    b = pfade.pfad("userspace", "date", "date.c", system="plus").read_text(encoding="ascii")
    assert a != b and "plan 50 R4" in b
    weg = [z.strip() for z in a.splitlines() if z not in b.splitlines()]
    assert weg == ["* date YYMMDDHHMM[.SS] : set date, if allowed", "int day, hour, mins, secs;", "year = gp(L->tm_year);", "year += 1900;"], weg


def _bauen(arbeit):
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "userspace" / "pipeline.py"), "bau", "date", "--arbeit", arbeit],
                       env=dict(os.environ, MUTOS_SYSTEM="plus"), capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stdout + r.stderr
    return open(os.path.join(arbeit, "bau", "neu.bin"), "rb").read()


@gast
def test_date_im_gast(tmp_path):
    if emu.fehlt():
        pytest.skip("emulator project missing")
    try:
        gast_as.pruefe_hilfsmittel()
        neu = _bauen(str(tmp_path / "bau"))
    except gast_as.Fehlt as e:
        pytest.skip(str(e))
    skript = []
    for i, x in enumerate(ALT):
        skript.append("/bin/date %s >/tmp/o%d\n./date2 %s >/tmp/n%d\n" % (x, i, x, i))
    for i, (x, _, _) in enumerate(NEU):
        skript.append("./date2 %s >/tmp/x%d\n" % (x, i))
    skript.append("./date2 -u 200002291200 >/tmp/u\n")
    rueck = ["o%d" % i for i in range(len(ALT))] + ["n%d" % i for i in range(len(ALT))] + ["x%d" % i for i in range(len(NEU))] + ["u"]
    erg = gast_as.gast_befehle(str(tmp_path / "g"), {"date2": neu, "t.sh": "".join(skript)}, ["sh t.sh"], rueck,
                               ausfuehrbar=("date2",))
    t = {n: (v or b"").decode("latin-1").strip() for n, v in erg.items()}

    def ohne_sek(z):
        return z if "bad" in z else z[:16] + z[19:]
    for i, x in enumerate(ALT):
        assert t["o%d" % i] and ohne_sek(t["n%d" % i]) == ohne_sek(t["o%d" % i]), (x, t["o%d" % i], t["n%d" % i])
    assert t["n0"].startswith("Sat Mar 14 15:30") and t["n0"].endswith("1987"), t["n0"]
    assert sum("bad conversion" in t["n%d" % i] for i in range(len(ALT))) == 6, t
    for i, (x, anfang, jahr) in enumerate(NEU):
        z = t["x%d" % i]
        if anfang is None:
            assert z == "date: bad conversion", (x, z)
        else:
            assert z.startswith(anfang) and z.endswith(jahr), (x, z)
    assert t["u"].startswith("Tue Feb 29 12:00") and t["u"].endswith("2000"), t["u"]
