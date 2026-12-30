"""Plan 69 J1..J3 (plan 71 D): job control of the EM1024 kernel of MUTOS-plus -- signals above 16, stop and continue,
SIGCHLD, wait3; process groups, the terminal (stop character, SIGTTIN, SIGTTOU); signal masks.

  host    test_tabellen     the tables of h/proc.h, h/user.h and seg0karte agree; the EM256 has none of it
  guest   over CP/A on em1024+mapper, the programs tests/data/jobs (jt.c and the overlay program ovj*.c), built on the
          host by the guest tools (kernbau.uebersetzen) with userspace/libjobs
          test_gast_<fall>  one per transition, see FAELLE; all run in one boot of the kernel under test
          test_gast_overlay an E831 program: handlers in overlay 2, the interrupted code in overlay 1
          jsig.c (cases l..t) process groups and signal masks, same boot
          test_gast_konsole, test_gast_tty1, test_gast_drucker (second boot, tools/plus/seriell_lauf.py): jtty.c on the
          console and on tty1, jlp.c closes the printer while ignored signals arrive
Kernel: built on the host, or $K1520_D_KERNEL.  Counter checks: $K1520_D_KERNEL = an older kernel (all red), or
$K1520_D_VAR = a spoiled variant of gastbau.py (jwait jorphan jtrace jcont jkill jstopc jchld; J2: jsusp jttin jttou;
J3: jsleep jmask jstay jpause).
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
from test_plus_em1024 import EM, _lauf  # noqa: E402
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
    # jsig.c (J2, J3)
    "l": ("gruppen", zeilen("selbst 1", "eigen 1", "get -1 3", "set -1 3", "killpg -1 22", "dazu 1", "killpg 0 0", "tot 9 9",
                            "killpg -1 3", "erbt 0", "eigene 0 0")),
    "m": ("fremder_benutzer", zeilen("stop %d" % STOP, "term -1 3", "gterm -1 3", "cont 0 0", "ende 768", "setfremd -1 1",
                                     "contfremd -1 3", "gcontfremd -1 3", "stop %d" % STOP, "gcont 0 0", "ende 1024")),
    "n": ("maske", zeilen("leer 1", "alt 1", "setzen 1", "unsperrbar 1", "gesperrt 0", "frei 1", "getrennt 0 1", "danach 1 1", "verworfen 1",
                          "stop %d" % STOP, "lebt 0", "ende 9", "noch 0", "tstp %d" % TSTP, "ende 1536",
                          "stop %d" % STOP, "ende 1280")),
    "o": ("gesperrt_schlafend", zeilen("read 1 x 0", "pause 0", "wait 1 512", "frei 1", "ende 0")),
    "p": ("verlorene_signale", zeilen("runden 150 150")),
    "q": ("sigvec", zeilen("mal 2 tief 1", "sperre 1 1 1", "quit 0 1", "bleibt 3", "frage 1 1", "behalten 1",
                           "pause -1 4 1 maske 1", "warten -1 1 maske 1", "einmal 2", "chld 2")),
    "r": ("fork_exec", zeilen("kind 2 maske 1", "ende 0", "exec maske 1", "vec 0", "ende 2")),
    "s": ("ptrace_maske", zeilen("halt 127 15", "halt 127 2", "ende 768")),
    "t": ("fehler_gesperrt", zeilen("seg 11")),
}
OVERLAY = ("stop 1 %d wert 1003\n" % STOP, "kind weiter 1001 cont 2002\n", "kind tstp 1002 2001\n",
           "ende 1 0 wert 1004\n", "pause -1 1005 2002\n", "ende\n")
LIBJOBS = ("jsignal.s", "wait3.s", "setpgrp.s", "getpgrp.s", "killpg.s", "sigblock.s", "sigsetm.s", "sigpause.s", "sigstay.s")
OBJEKTE = " ".join(n[:-1] + "o" for n in LIBJOBS)
JSIG = "lmnopqrst"


def test_tabellen():
    n = seg0karte.param("NPROC", "em1024")
    t = dict((name, g) for name, _, g in seg0karte.unten("em1024"))
    assert t["_pjob"] == 8 * n
    assert not seg0karte.unten("em256")
    h = pfade.pfad("kernel", "h", "proc.h", system="plus").read_text(encoding="latin-1")
    body = re.search(r"struct pjob \{(.*?)\n\};", h, re.S).group(1)
    assert 2 * len(re.findall(r"unsigned", body)) + len(re.findall(r"\tchar\t", body)) == 8
    for name in LIBJOBS + ("sigvec.c", "include/signal.h", "include/jobctl.h"):
        pfade.pfad("userspace", "libjobs", name, system="plus").read_bytes().decode("ascii")
    # the codes and numbers of the headers are those of the kernel
    tty = pfade.pfad("kernel", "h", "tty.h", system="plus").read_text(encoding="latin-1")
    kopf = pfade.pfad("userspace", "libjobs", "include", "jobctl.h", system="plus").read_text()
    for n in ("TIOCGLTC", "TIOCSLTC", "TIOCSPGRP", "TIOCGPGRP", "TIOCLGET", "TIOCLSET", "TIOCLBIC", "TIOCLBIS"):
        werte = [re.search(r"#define\s+%s\s+(\S+)" % n, t).group(1) for t in (tty, kopf)]
        assert werte[0] == werte[1], n
    sig = pfade.pfad("userspace", "libjobs", "include", "signal.h", system="plus").read_text()
    for n in ("NSIGX", "SIGSTOP", "SIGTSTP", "SIGCONT", "SIGCHLD", "SIGTTIN", "SIGTTOU"):
        assert int(re.search(r"#define\s+%s\s+(\d+)" % n, sig).group(1)) == seg0karte.param(n, "em1024"), n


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
    """jt, jsig, jtty, jlp and ovj, built on the host by the guest tools"""
    dateien = {"b/" + p.name: p.read_bytes() for p in sorted(DATEN.iterdir()) if p.suffix == ".c"}
    for n in LIBJOBS + ("sigvec.c", "include/signal.h", "include/jobctl.h"):
        dateien["b/" + n.split("/")[-1]] = pfade.pfad("userspace", "libjobs", n, system="plus").read_bytes()
    # sigvec.c includes <signal.h> of plan 69, taken from the source folder
    dateien["b/sigvec.c"] = dateien["b/sigvec.c"].replace(b"#include <signal.h>", b'#include "signal.h"')
    dateien["b/ld.c"] = pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes()
    dateien["b/ovl.s"] = pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes()
    b = ["cd /b && cc -O -c sigvec.c >/tmp/as.log 2>&1"]
    b += ["as -u -o %so %s >>/tmp/as.log 2>&1" % (n[:-1], n) for n in LIBJOBS + ("ovl.s",)]
    b += ["cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1",
          "cc -O -s -o /tmp/jt jt.c jsignal.o wait3.o >/tmp/cc.log 2>&1",
          "cc -O -s -o /tmp/jsig jsig.c sigvec.o %s >>/tmp/cc.log 2>&1" % OBJEKTE,
          "cc -O -s -o /tmp/jtty jtty.c %s >>/tmp/cc.log 2>&1" % OBJEKTE,
          "cc -O -s -o /tmp/jlp jlp.c jsignal.o >>/tmp/cc.log 2>&1",
          "cc -O -c ovj0.c ovj1.c ovj2.c >>/tmp/cc.log 2>&1",
          "/tmp/ldn -u _etext %s -i -o /tmp/ovj ovj0.o wait3.o sigblock.o sigpause.o -Z ovj1.o -Z ovj2.o -Y ovl.o -lc" % OV.LINK]
    namen = ["jt", "jsig", "jtty", "jlp", "ovj"]
    erg = uebersetzen(os.path.join(ablage, "bau"), dateien, b, namen + ["cc.log", "as.log"], frist=40_000_000_000)
    assert all(erg.get(n) for n in namen), (_lies(erg, "cc.log"), _lies(erg, "as.log"))
    assert OV.Aus(erg["ovj"]).magic == OV.E831
    return {n: erg[n] for n in namen}


def _lies(erg, n):
    return (erg.get(n) or b"").decode("latin-1")


@pytest.fixture(scope="module")
def lauf(ablage, kern, programme):
    """all cases in one boot -> {letter: output}"""
    _need()
    wahl = os.environ.get("K1520_D_FAELLE") or "".join(FAELLE) + "O"     # O = the overlay program
    befehle = ["./%s %s >/tmp/%s 2>&1" % ("jsig" if c in JSIG else "jt", c, c) for c in FAELLE if c in wahl]
    rueck = [c for c in FAELLE if c in wahl]
    if "O" in wahl:
        befehle.append("./ovj >/tmp/ovj 2>&1 || cat /dev/null")
        rueck.append("ovj")
    from pathlib import Path
    erg, aus, log = _lauf(Path(ablage), kern, befehle, rueck, quellen=programme, ausfuehrbar=list(programme),
                          frist=int(os.environ.get("K1520_D_FRIST") or 30_000_000_000))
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


@gast
def test_gast_gruppen(lauf):
    _fall(lauf, "l")


@gast
def test_gast_fremder_benutzer(lauf):
    _fall(lauf, "m")


@gast
def test_gast_maske(lauf):
    _fall(lauf, "n")


@gast
def test_gast_gesperrt_schlafend(lauf):
    _fall(lauf, "o")


@gast
def test_gast_verlorene_signale(lauf):
    _fall(lauf, "p")


@gast
def test_gast_sigvec(lauf):
    _fall(lauf, "q")


@gast
def test_gast_fork_exec(lauf):
    _fall(lauf, "r")


@gast
def test_gast_ptrace_maske(lauf):
    _fall(lauf, "s")


@gast
def test_gast_fehler_gesperrt(lauf):
    _fall(lauf, "t")


# ------------------------------------------------------------------------------------------ the terminal and the printer

# the lines of /tmp/jtres; T0 (the group of sh, not made with setpgrp) only on the console
TTY_T0 = ("nojob 1 10", "T0 0 0")
TTY = ("grp 1 1", "T1 %d 0" % TSTP, "T2 %d 0" % TTIN, "got 4 97", "T3 1792 0", "T4 %d 64" % TTOU, "T4e 0 0",
       "T5 %d 0" % TTOU, "T6 0 0", "T7i 0 0", "T7r -1 5", "T7 0 0", "T7bi 0 0", "T7br -1 5", "T7b 0 0", "T7z 0 0", "T7y 0 0",
       "T8r -1 5", "T9 %d 0" % TSTP, "got9 2 113", "T9k 9 0",
       "T9e 0 0", "T10r 1 120", "T10 0 0", "fremd -1 1", "ende 0 0")
# prompt -> what the test types: suspend (^Z) or a line
EINGABEN = (("R1", "\x1a"), ("R2", "abc\r"), ("R9", "\x1a"), ("R10", "q\r"), ("R11", "x\x1a"))


def _soll_tty(konsole):
    kopf = ("aus 255 255", "an 26 255") + (TTY_T0 if konsole else ())
    return "".join(x + "\n" for x in kopf + TTY)


def _taste(g, z):
    """one key on the console; control characters with CTRL"""
    if ord(z) < 32 and z != "\r":
        g.e.key_press(ord(z) + 96, False, True)
        g.laufe(300_000)
        g.e.key_release(ord(z) + 96)
        g.laufe(300_000)
    else:
        g.tippe(z)


def _sitzung(g, l1, dev):
    """run jtty on dev ("-" the console) and type at its prompts -> the lines of /tmp/jtres"""
    konsole = dev == "-"
    l1.puffer.clear()

    def warte(marke):
        if konsole:
            g.warte(marke, 1_500_000_000)
        else:
            g.warte_bis(lambda: marke.encode() + b"\r" in bytes(l1.puffer), 1_500_000_000, was=marke)

    g.tippe("./jtty %s\r" % dev)
    for marke, text in (((("R0", "y\x1a\r"),) if konsole else ()) + EINGABEN):
        warte(marke)
        g.laufe(8_000_000)
        if konsole:
            for z in text:
                _taste(g, z)
        else:
            l1.sende(text.encode())
    warte("FERTIG")
    g.laufe(8_000_000)
    l1.puffer.clear()
    g.tippe("cat /tmp/jtres >/dev/tty1\r")
    g.warte_bis(lambda: b"ende 0 0" in bytes(l1.puffer), 1_500_000_000, was="/tmp/jtres on tty1")
    g.laufe(4_000_000)
    return bytes(b & 0x7F for b in l1.puffer).decode("ascii").replace("\r", "").replace("\0", "")


@pytest.fixture(scope="module")
def leitungen(ablage, kern, programme):
    """one boot with the serial lines: console, tty1, printer -> {name: text or the error}"""
    _need()
    import seriell_lauf as S
    with open(kern, "rb") as f:
        g = S.Gast(os.path.join(ablage, "seriell"), f.read(), {n: programme[n] for n in ("jtty", "jlp")}, em=EM, drucker=True)
    wahl = os.environ.get("K1520_D_LEITUNGEN") or "ktd"
    erg = {}
    try:
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    try:
        l1, l2 = g.leitung(0), g.leitung(2)
        g.anmelden()
        for c, name, lauf_ in (("k", "konsole", lambda: _sitzung(g, l1, "-")), ("t", "tty1", lambda: _sitzung(g, l1, "/dev/tty1")),
                               ("d", "drucker", lambda: _drucker(g, l2))):
            if c not in wahl:
                continue
            try:
                erg[name] = lauf_()
            except TimeoutError as e:
                l1.puffer.clear()           # what jtty reported until then
                g.tippe("\rcat /tmp/jtres >/dev/tty1\r")
                g.laufe(60_000_000)
                erg[name] = "TIMEOUT %s\n%s" % (e, bytes(b & 0x7F for b in l1.puffer).decode("ascii", "replace"))
                break           # the machine hangs or waits in the program: nothing more can be typed
            with open(os.path.join(ablage, "aus_" + name), "w") as f:
                f.write(erg[name])
    finally:
        with open(os.path.join(ablage, "seriell", "schirm.txt"), "w") as f:
            f.write(g.bild())
        g.ende()
    return erg


def _drucker(g, l2):
    l2.puffer.clear()
    g.tippe("./jlp\r")
    g.warte("LPZU", 1_500_000_000)
    g.laufe(40_000_000)         # what is still in the ring of the U880
    return bytes(b & 0x7F for b in l2.puffer).decode("ascii")


@gast
def test_gast_konsole(leitungen):
    assert leitungen.get("konsole") == _soll_tty(True), leitungen


@gast
def test_gast_tty1(leitungen):
    assert leitungen.get("tty1") == _soll_tty(False), leitungen


@gast
def test_gast_drucker(leitungen):
    t = leitungen.get("drucker") or ""
    # a letter is doubled now and then on this line (seen with the J1 kernel too): only completeness counts here
    zeilen_ = [int(n) for n in re.findall(r"zeile (\d+) abc[a-z]+xyz", t)]
    assert zeilen_ == list(range(20)), (zeilen_, t[-200:])
