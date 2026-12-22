"""Plan 50 R3: the plus kernel and the real time clock of the GIDE card, over CP/A.

Guest (`gast`, K1520_PLUS_KERNEL, emulator project, a few minutes per boot): the machine is driven from Python (tools/plus/seriell_lauf.py); the RTC is
set and read back through the C API of the emulator, independently of mutos_io and the kernel.

* switch on (byte 51 of the patch block of M8KBOOT.COM): `date` after the boot equals the RTC; `date` sets the RTC;
* switch off (the shipped M8KBOOT.COM): the time is the one of the super block, the RTC is never written;
`date` here is the one of plan 50 R4, built in the guest and carried on the work disk (the root disk has the original one,
  which cannot set a year after 1999);
* switch on without a clock chip, with a clock that holds no valid date, and with a mutos_io that does not answer: the
  time of the super block stays, the system runs on.
"""
import pfade  # noqa: F401  plan 66 (tools/ is on sys.path through conftest.py)
import calendar
import ctypes
import datetime
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import emu  # noqa: E402
import test_plus_rtc_date as DATE  # noqa: E402

gast = pytest.mark.gast
VORHER = "ed06e3e"          # state before plan 50: mutoscpa without the clock handler (class 3 unit 1 ignores the request)
MONATE = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    return open(datei, "rb").read()


def _com(an):
    """M8KBOOT.COM with the clock switched on/off (patch block byte 51, checksum fixed)."""
    com = bytearray(pfade.pfad("mutos_io", "cpa", "m8kboot.com").read_bytes())
    i = bytes(com).index(b"M8KCFG")
    com[i + 51] = 1 if an else 0
    com[i + 127] = (-sum(com[i:i + 127])) % 256
    return bytes(com)


@pytest.fixture(scope="module")
def datum(tmp_path_factory):
    """The plus `date` as built in the guest."""
    if emu.fehlt():
        pytest.skip("emulator project missing")
    try:
        DATE.gast_as.pruefe_hilfsmittel()
        return DATE._bauen(str(tmp_path_factory.mktemp("date")))
    except DATE.gast_as.Fehlt as e:
        pytest.skip(str(e))


def sek(*a):
    return calendar.timegm(datetime.datetime(*a).timetuple())


class Uhrgast:
    """seriell_lauf.Gast plus the RTC: `stellen` = Unix seconds written to the chip before the kernel starts, chip=False = not fitted."""

    def __init__(self, arbeit, datum, an, stellen=None, chip=True, io_quelle=None):
        import seriell_lauf as S

        aussen = self

        class Gast(S.Gast):
            def warte(self, text, max_zyklen, chunk=400_000):
                r = super().warte(text, max_zyklen, chunk)
                if text == "ready (r)" and stellen is not None:
                    aussen.stellen(stellen)
                return r

        try:
            self.g = Gast(str(arbeit), _kern(), {"date2": datum}, com=_com(an), io_quelle=io_quelle)
        except S.Fehlt as e:
            pytest.skip(str(e))
        if not chip:
            k = self.g.k

            class Ohne:
                def __getattr__(self, n):
                    return getattr(k, n)

                def K1520Emulator(self, **kw):
                    kw["gide"] = dict(kw["gide"], rtc=False)
                    return k.K1520Emulator(**kw)
            self.g.k = Ohne()
        self.S = S

    def __enter__(self):
        try:
            self.g.boot()
        except self.S.Fehlt as e:
            pytest.skip(str(e))
        self.startschirm = self.g.bild()
        self.g.anmelden()
        return self

    def __exit__(self, *a):
        self.g.ende()

    def stellen(self, t):
        from app.core_binding import k1520
        assert k1520._lib.k1520_gide_rtc_stellen(self.g.e._handle, t)

    def rtc(self):
        from app.core_binding import k1520
        t = ctypes.c_int64()
        assert k1520._lib.k1520_gide_rtc_zeit(self.g.e._handle, ctypes.byref(t))
        return t.value

    def date(self, argument=""):
        """Run `date [argument]` -> Unix seconds of the line it prints."""
        self.g.kommando("./date2 " + argument if argument else "./date2")
        z = re.findall(r"(?:Sun|Mon|Tue|Wed|Thu|Fri|Sat) (\w{3}) ([ \d]\d) (\d\d):(\d\d):(\d\d) \w+ (\d{4})", self.g.bild())
        assert z, self.g.bild()
        mon, tag, h, m, s, jahr = z[-1]
        return sek(int(jahr), MONATE.index(mon) + 1, int(tag), int(h), int(m), int(s))


@gast
def test_uhr_beim_start_und_date(tmp_path, datum):
    with Uhrgast(tmp_path, datum, True, stellen=sek(2000, 2, 29, 12, 34, 0)) as u:
        assert "rtc:" not in u.startschirm, u.startschirm
        d = u.date()
        r = u.rtc()
        assert 0 <= r - d <= 15, (d, r)
        assert sek(2000, 2, 29, 12, 34, 0) <= d <= sek(2000, 2, 29, 12, 44, 0), d
        # stime writes the clock: old form, new form, the last year of the range
        for eingabe, soll in (("9912312300", sek(1999, 12, 31, 23)), ("200305060708", sek(2003, 5, 6, 7, 8)),
                              ("203712312300", sek(2037, 12, 31, 23))):
            u.date(eingabe)
            r = u.rtc()
            assert 0 <= r - soll <= 30, (eingabe, r, soll)
            d = u.date()
            assert 0 <= d - soll <= 60, (eingabe, d, soll)


@gast
def test_schalter_aus_und_ohne_uhr(tmp_path, datum):
    """Switch off: the time of the super block, the RTC untouched.  Switch on without a chip: the same time, a message, `date` works."""
    zeiten = {}
    with Uhrgast(tmp_path / "aus", datum, False, stellen=sek(2033, 3, 4, 5, 6, 0)) as u:
        zeiten["aus"] = u.date()
        assert "rtc:" not in u.startschirm
        assert datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=zeiten["aus"]) < datetime.datetime(2033, 1, 1)
        u.date("200305060708")
        r = u.rtc()
        assert 0 <= r - sek(2033, 3, 4, 5, 6, 0) <= 600, r          # still the value from before, counting
        assert u.date() < sek(2004, 1, 1)
    with Uhrgast(tmp_path / "ohne", datum, True, chip=False) as u:
        assert "rtc: not read" in u.startschirm, u.startschirm
        zeiten["ohne"] = u.date()
        u.date("200305060708")
        assert 0 <= u.date() - sek(2003, 5, 6, 7, 8) <= 60
    assert abs(zeiten["aus"] - zeiten["ohne"]) <= 120, zeiten


@gast
def test_ungueltige_uhr(tmp_path, datum):
    """The clock holds the year 50 (2050): refused, the time of the super block stays; `date` sets the clock right."""
    with Uhrgast(tmp_path, datum, True, stellen=sek(2050, 6, 1)) as u:
        assert "rtc: not read" in u.startschirm, u.startschirm
        assert u.date() < sek(2038, 1, 1)
        u.date("200305060708")
        assert 0 <= u.rtc() - sek(2003, 5, 6, 7, 8) <= 30


@gast
def test_keine_antwort(tmp_path, datum):
    """A mutos_io that never answers (the one before plan 50): the kernel gives up after the bounded wait and never asks again
    (a second request on the busy unit would halt mutos_io with 'B')."""
    q = tmp_path / "alt.mac"
    q.write_bytes(subprocess.run(["git", "show", "%s:mutos-plus/mutos_io/src/mutoscpa.mac" % VORHER], cwd=str(PROJECT_ROOT), check=True,
                                 stdout=subprocess.PIPE).stdout)
    with Uhrgast(tmp_path / "m", datum, True, stellen=sek(2000, 2, 29, 12), io_quelle=str(q)) as u:
        assert "rtc: not read" in u.startschirm, u.startschirm
        assert u.date() > sek(2020, 1, 1)         # the super block of the disk (built today), not the clock (2000)
        u.date("200305060708")
        u.date("200305060709")                  # with a second request mutos_io would stop here
        assert 0 <= u.date() - sek(2003, 5, 6, 7, 9) <= 60
        assert 0 <= u.rtc() - sek(2000, 2, 29, 12) <= 600
