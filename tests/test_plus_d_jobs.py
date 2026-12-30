"""Plan 69 J1 (plan 71 D): job control of the EM1024 kernel of MUTOS-plus -- signals above 16, stop and continue,
SIGCHLD, wait3.

  host    test_tabellen     the tables of h/proc.h, h/user.h and seg0karte agree; the EM256 has none of it
  guest   over CP/A on em1024+mapper, the programs tests/data/jobs (jt.c and the overlay program ovj*.c), built on the
          host by the guest tools (kernbau.uebersetzen) with userspace/libjobs
          test_gast_<fall>  one per transition, see FAELLE; all run in one boot of the kernel under test
          test_gast_overlay an E831 program: handlers in overlay 2, the interrupted code in overlay 1
Kernel: built on the host, or $K1520_D_KERNEL.  Counter checks: $K1520_D_KERNEL = an older kernel (all red), or
$K1520_D_VAR = a spoiled variant of gastbau.py (jwait jorphan jtrace jcont jkill jstopc jchld).
The overlay case has no variant of its own, it is red with m13 only: the trampoline of ovl.o maps the interrupted
overlay itself, so ovsig stays green.
$K1520_D_ARBEIT keeps programs and screen outputs.
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import seg0karte  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from kernbau import kernbau, uebersetzen  # noqa: E402
from test_plus_em1024 import _lauf  # noqa: E402
import test_plus_overlay_ld as OV  # noqa: E402

gast = pytest.mark.gast
DATEN = PROJECT_ROOT / "tests" / "data" / "jobs"

# status of a stopped child: (signal << 8) | 0177
STOP, TSTP, TTIN, TTOU = (n << 8 | 127 for n in (17, 18, 21, 22))
INT = 2 << 8 | 127


def zeilen(*z):
    return "".join(x + "\n" for x in z) + "fertig\n"


# case letter -> (test name, expected output)
FAELLE = {
    "a": ("rechnend", zeilen("stop %d" % STOP, "steht 1", "nochmal 0", "laeuft 1", "tstp %d steht 1" % TSTP, "laeuft 1",
                             "ende 9")),
    "b": ("schlafend", zeilen("stop %d" % STOP, "angehalten keine", "ende 0", "gelesen 1 120 0", "stop %d" % TSTP,
                              "wartet 0 keine", "ende 0", "gelesen 1 121 0", "stop %d" % STOP, "angehalten 0 keine",
                              "ende 0", "wecker 1 2 3")),
    "c": ("ausgelagert", zeilen("opfer r", "stop %d" % STOP, "aus -6", "zustand 1", "aus -1", "stop %d" % STOP, "zustand 6",
                                "opfer ende 0")),
    "d": ("sigstop_fest", zeilen("fangen -1 22", "ignorieren -1 22", "kill -1 22", "zuhoch -1", "alt 0", "alt 1",
                                 "ignoriert 0", "stop %d" % STOP, "stop %d" % TTIN, "stop %d" % TTOU, "ende 0",
                                 "gefangen 1 0 0")),
    "e": ("sigcont", zeilen("wartet 0 keine", "ende 0", "gelesen 1 122 0", "laeuft 1", "laeuft 1", "stop %d" % STOP,
                            "ende 0", "handler 2 0 0")),
    "f": ("wait3", zeilen("ohne -1 10", "ohne -1 10", "option -1 22", "laeuft 0 1234", "still 0", "melden 1",
                          "status %d" % STOP, "einmal 0", "weiter 0", "wieder %d" % STOP, "tot 9", "zombie 768")),
    "g": ("altes_wait", zeilen("wait 1 1280", "wait -1 4", "melden %d" % STOP)),
    "h": ("sigchld", zeilen("chld 0", "stop %d" % STOP, "chld 1", "chld 1", "tot 9", "chld 2", "read 1 0", "chld 2")),
    "i": ("ptrace", zeilen("halt 1 %d" % INT, "lesen 4711", "halt 1 %d" % STOP, "bleibt 0", "lesen 4711",
                           "halt 1 %d" % TSTP, "ende 1 1792", "stop %d" % STOP, "fremd -1 3", "tot 9")),
    "j": ("elternende", zeilen("weg -1 3", "da 0 laeuft 1", "tstp laeuft 1", "ttin laeuft 1")),
    "k": ("kill", zeilen("stop %d" % STOP, "bleibt 0 laeuft 0", "tot 15", "stop %d" % STOP, "tot 9")),
}
OVERLAY = ("stop 1 %d wert 1003\n" % STOP, "kind weiter 1001 cont 2002\n", "kind tstp 1002 2001\n",
           "ende 1 0 wert 1004\n", "ende\n")


def test_tabellen():
    n = seg0karte.param("NPROC", "em1024")
    t = dict((name, g) for name, _, g in seg0karte.unten("em1024"))
    assert t["_pjob"] == 8 * n
    assert not seg0karte.unten("em256")
    h = pfade.pfad("kernel", "h", "proc.h", system="plus").read_text(encoding="latin-1")
    body = re.search(r"struct pjob \{(.*?)\n\};", h, re.S).group(1)
    assert 2 * len(re.findall(r"unsigned", body)) + len(re.findall(r"\tchar\t", body)) == 8
    for name in ("jsignal.s", "wait3.s"):
        pfade.pfad("userspace", "libjobs", name, system="plus").read_bytes().decode("ascii")


def _ablage(tmp_path_factory):
    d = os.environ.get("K1520_D_ARBEIT")
    return d if d else str(tmp_path_factory.mktemp("jobs"))


@pytest.fixture(scope="module")
def ablage(tmp_path_factory):
    d = _ablage(tmp_path_factory)
    os.makedirs(d, exist_ok=True)
    return d


@pytest.fixture(scope="module")
def kern(ablage):
    k = os.environ.get("K1520_D_KERNEL")
    if k:
        return k
    var = os.environ.get("K1520_D_VAR")
    return os.path.join(kernbau(os.path.join(ablage, "kern" + (var or "")), "em1024", var), "mutos_1216")


@pytest.fixture(scope="module")
def programme(ablage):
    """jt and ovj, built on the host by the guest tools"""
    dateien = {"b/" + p.name: p.read_bytes() for p in sorted(DATEN.iterdir()) if p.suffix == ".c"}
    for n in ("jsignal.s", "wait3.s"):
        dateien["b/" + n] = pfade.pfad("userspace", "libjobs", n, system="plus").read_bytes()
    dateien["b/ld.c"] = pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes()
    dateien["b/ovl.s"] = pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes()
    b = ["cd /b && as -u -o jsignal.o jsignal.s >/tmp/as.log 2>&1", "as -u -o wait3.o wait3.s >>/tmp/as.log 2>&1",
         "as -u -o ovl.o ovl.s >>/tmp/as.log 2>&1", "cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1",
         "cc -O -s -o /tmp/jt jt.c jsignal.o wait3.o >/tmp/cc.log 2>&1", "cc -O -c ovj0.c ovj1.c ovj2.c >>/tmp/cc.log 2>&1",
         "/tmp/ldn -u _etext %s -i -o /tmp/ovj ovj0.o wait3.o -Z ovj1.o -Z ovj2.o -Y ovl.o -lc" % OV.LINK]
    erg = uebersetzen(os.path.join(ablage, "bau"), dateien, b, ["jt", "ovj"], frist=20_000_000_000)
    assert erg["jt"] is not None and erg["ovj"] is not None, erg
    assert OV.Aus(erg["ovj"]).magic == OV.E831
    return erg


def _lies(erg, n):
    return (erg.get(n) or b"").decode("latin-1")


@pytest.fixture(scope="module")
def lauf(ablage, kern, programme):
    """all cases in one boot -> {letter: output}"""
    _need()
    wahl = os.environ.get("K1520_D_FAELLE") or "".join(FAELLE) + "o"     # o = the overlay program
    befehle = ["./jt %s >/tmp/%s 2>&1" % (c, c) for c in FAELLE if c in wahl]
    rueck = [c for c in FAELLE if c in wahl]
    if "o" in wahl:
        befehle.append("./ovj >/tmp/ovj 2>&1 || cat /dev/null")
        rueck.append("ovj")
    from pathlib import Path
    erg, aus, log = _lauf(Path(ablage), kern, befehle, rueck, quellen=programme, ausfuehrbar=list(programme),
                          frist=30_000_000_000)
    t = {n: _lies(erg, n) for n in list(FAELLE) + ["ovj"]}
    for n in rueck:
        with open(os.path.join(ablage, "aus_" + n), "w") as f:
            f.write(t[n])
    t["haenger"] = aus["haenger"]
    t["panic"] = "panic" in log
    return t


def _fall(lauf, c):
    name, soll = FAELLE[c]
    assert not lauf["panic"]
    assert lauf[c] == soll, "%s:\n%s\n(haenger: %s)" % (name, lauf[c], lauf["haenger"])


@gast
def test_gast_rechnend(lauf):
    _fall(lauf, "a")


@gast
def test_gast_schlafend(lauf):
    _fall(lauf, "b")


@gast
def test_gast_ausgelagert(lauf):
    _fall(lauf, "c")


@gast
def test_gast_sigstop_fest(lauf):
    _fall(lauf, "d")


@gast
def test_gast_sigcont(lauf):
    _fall(lauf, "e")


@gast
def test_gast_wait3(lauf):
    _fall(lauf, "f")


@gast
def test_gast_altes_wait(lauf):
    _fall(lauf, "g")


@gast
def test_gast_sigchld(lauf):
    _fall(lauf, "h")


@gast
def test_gast_ptrace(lauf):
    _fall(lauf, "i")


@gast
def test_gast_elternende(lauf):
    _fall(lauf, "j")


@gast
def test_gast_kill(lauf):
    _fall(lauf, "k")


@gast
def test_gast_overlay(lauf):
    assert not lauf["panic"]
    t = lauf["ovj"]
    assert sorted(t.splitlines(True)) == sorted(OVERLAY), t
