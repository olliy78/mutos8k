"""Plan 69 J4 (plan 71 D): job control as the user sees it -- csh with JOBCTL and vi with SIGTSTP on the console of the
EM1024, adb with the names of the new signals.

  host   the switches of the build: csh and ex with -DJOBCTL, the job control members in libc (plan 71 E3b)
  guest  (skipped without $K1520_E831_KERNEL) one boot, one long session typed at the console (tools/plus/seriell_lauf.py):
         ^Z jobs bg fg ^C, kill %1, stop, a pipeline stopped and continued, a background job that reads, ^D, sh under
         csh, vi stopped and continued, the terminal after csh, logout with a stopped job and the next login; adb shows
         "tty stop" for a traced process that gets SIGTSTP

csh and ex: $K1520_E831_BIN/<name> (a finished build) or built in the guest (tools/userspace/ovbau.py).  Counter checks:
$K1520_E831_BIN with programs built without JOBCTL, or with a csh that does not put the terminal back.
"""
import json
import os
import re

import pytest

import ovhilfe
import pfade
from conftest import PROJECT_ROOT
from test_plus_aout import V7INC, _quelle

T = ovhilfe.QUELLEN
DATEN = PROJECT_ROOT / "tests" / "data" / "jobs"
ESC = 0x01000000


def test_schalter():
    for n in ("csh", "ex"):
        k = json.loads((T / n / "ovbau.json").read_text())
        assert "-DJOBCTL" in k["defs"], n
        assert "jobs" not in k, n      # plan 71 E3b: in the delivered libc.a
    for f in ("sigvec.c", "sigsetm.s", "include/signal.h", "include/jobctl.h"):
        pfade.pfad("userspace", "libc", f, system="plus").read_bytes().decode("ascii")
    assert "jtrest(FSHTTY)" in (T / "csh" / "sh.c").read_text(encoding="latin-1")


@pytest.fixture(scope="module")
def ablage(tmp_path_factory):
    d = os.environ.get("K1520_J4_ARBEIT") or str(tmp_path_factory.mktemp("j4"))
    os.makedirs(d, exist_ok=True)
    return d


@pytest.fixture(scope="module")
def programme(ablage):
    """csh and ex (E831), lsh, ab and adb (guest tools on the host)"""
    from kernbau import uebersetzen
    d = {"b/lsh.c": (DATEN / "lsh.c").read_bytes(), "b/ab.c": (DATEN / "ab.c").read_bytes()}
    for p in sorted(pfade.pfad("userspace", "adb", system="plus").iterdir()):
        if p.suffix in (".c", ".h"):
            d["b/adb/" + p.name] = p.read_bytes()
    for h in ("types.h", "param.h", "dir.h", "reg.h", "user.h"):
        d["b/adb/" + h] = _quelle("kernel", "h", h)
    d["b/adb/setjmp.h"] = (V7INC / "setjmp.h").read_bytes()
    erg = uebersetzen(os.path.join(ablage, "bau"), d,
                      ["cd /b && cc -O -s -o /tmp/lsh lsh.c >/tmp/cc.log 2>&1", "cc -O -s -o /tmp/ab ab.c >>/tmp/cc.log 2>&1",
                       "cd adb && cc -O -s -I. -o /tmp/adb *.c >/tmp/adb.log 2>&1"], ["lsh", "ab", "adb", "cc.log", "adb.log"],
                      frist=40_000_000_000)
    assert erg.get("lsh") and erg.get("ab") and erg.get("adb"), erg
    p = {n: erg[n] for n in ("lsh", "ab", "adb")}
    # sleep and ps of MUTOS-plus: the minimal root and usr disks have neither
    for n, f in (("sleep", "ergaenzung/sleep/fertig/sleep.bin"), ("ps", "ps/fertig/ps.bin")):
        with open(os.path.join(PROJECT_ROOT, "mutos-plus", "userspace", f), "rb") as h:
            p[n] = h.read()
    for n in ("csh", "ex"):
        p[n] = ovhilfe.programm(n, os.path.join(ablage, "ov_" + n))
    return p


def _dazu(img, ablage, dateien):
    """add the executables `dateien` to the MUTOS disk img"""
    import gast_as
    import gastlauf
    q = os.path.join(ablage, "tmp_q")
    os.makedirs(q, exist_ok=True)
    for n, t in dateien.items():
        with open(os.path.join(q, n), "wb") as f:
            f.write(t)
    gastlauf._put(img, [os.path.join(q, n) for n in sorted(dateien)])
    for n in dateien:
        gast_as._lauf([gast_as.disktool(), "attr", img, n, "--mode", "0755"])


class Konsole:
    def __init__(self, g):
        self.g = g
        self.bilder = {}
        self.marke = 0

    def taste(self, code, ctrl=False):
        g = self.g
        g.e.key_press(code, False, ctrl)
        g.laufe(300_000)
        g.e.key_release(code)
        g.laufe(300_000)

    def strg(self, z, warte=40_000_000):
        """a control character, then some time for what it does"""
        self.taste(ord(z), True)
        self.g.laufe(warte)

    def zeile(self, text, warte=60_000_000):
        self.g.tippe(text + "\r")
        self.g.laufe(warte)

    def csh(self, name):
        """the shell (csh) has read everything before: it prints the mark; then the screen is kept under `name`"""
        self.marke += 1
        self.g.tippe('echo k"m"%d\r' % self.marke)
        self.g.warte("km%d" % self.marke, 1_500_000_000)
        self.g.laufe(20_000_000)
        self.bilder[name] = self.g.bild()

    def sh(self, name):
        """the same for sh, which has no echo: cat of a mark file on /mnt"""
        self.g.nr += 1
        self.g.tippe("cat /mnt/e%02d\r" % self.g.nr)
        self.g.warte("ENDE%02d" % self.g.nr, 1_500_000_000)
        self.g.laufe(20_000_000)
        self.bilder[name] = self.g.bild()


def _sitzung(k):
    g = k.g
    # ---- csh under sh: stop, jobs, bg, fg
    k.zeile("./csh", 120_000_000)
    k.zeile('set prompt="c> "')
    k.zeile("set path=(/tmp /bin /usr/bin /mnt)")
    k.csh("start")
    k.zeile("sleep 3000", 100_000_000)
    k.strg("z")
    k.csh("halt")
    k.zeile("jobs")
    k.zeile("ps", 200_000_000)        # "ps a" would mean the user a
    k.csh("jobs_halt")
    k.zeile("bg")
    k.zeile("jobs")
    k.csh("bg")
    k.zeile("fg %1", 100_000_000)     # bg leaves no current job (original csh)
    k.strg("c", 80_000_000)
    k.zeile("jobs")
    k.csh("fg_int")
    # ---- kill %1, stop
    k.zeile("sleep 3000 &")
    k.zeile("kill %1", 100_000_000)
    k.zeile("jobs")
    k.csh("kill")
    k.zeile("sleep 3000 &")
    k.zeile("stop %1", 100_000_000)
    k.zeile("jobs")
    k.csh("stop")
    k.zeile("kill %1", 100_000_000)
    k.zeile("jobs")
    k.csh("stop_kill")
    # ---- a pipeline is stopped and continued
    k.zeile('(sleep 30; echo pf"ei"fe) | cat', 40_000_000)
    k.strg("z")
    k.zeile("jobs")
    k.csh("pipe_halt")
    g.tippe("fg\r")
    g.warte("pfeife", 1_500_000_000)
    k.csh("pipe_fg")
    # ---- a background job that reads stops; in the foreground it reads; ^D ends it
    k.zeile("cat &", 100_000_000)
    k.zeile("jobs")
    k.csh("ttin")
    k.zeile("fg", 60_000_000)
    k.zeile("hallo")
    k.strg("d", 80_000_000)
    k.zeile("jobs")
    k.csh("eof")
    # ---- sh under csh: the end of input is ^D there too, ^Z stops it
    k.zeile("sh", 120_000_000)
    k.sh("sh")
    k.zeile("cat")
    k.zeile("drin")
    k.strg("d", 80_000_000)
    k.sh("sh_eof")
    k.strg("z", 80_000_000)
    k.csh("sh_halt")
    k.zeile("fg", 60_000_000)
    k.sh("sh_fg")
    k.strg("d", 100_000_000)
    k.csh("sh_ende")
    # ---- vi: stop, work in the shell, continue, write
    k.zeile("setenv TERMCAP /mnt/termcap")
    k.zeile("setenv TERM console")
    g.tippe("/tmp/vi f.txt\r")
    g.warte("charlie", 2_000_000_000)
    g.laufe(150_000_000)        # vi sets the terminal and flushes what was typed before
    g.tippe("ineu")
    k.taste(ESC)
    g.laufe(100_000_000)
    k.strg("z", 150_000_000)
    k.zeile("jobs")
    k.csh("vi_halt")
    k.zeile("fg", 250_000_000)
    k.bilder["vi_fg"] = g.bild()
    g.tippe(":wq\r")
    g.warte("characters", 2_000_000_000)
    g.laufe(100_000_000)
    k.zeile("cat f.txt")
    k.csh("vi_ende")
    # ---- ^D leaves csh, sh has its end of input (^Z) again
    k.strg("d", 150_000_000)
    k.sh("zurueck")
    k.zeile("cat")
    k.zeile("nochmal")
    k.strg("z", 80_000_000)
    k.sh("sh_wieder")
    # ---- csh as login shell: logout with a stopped job, the next login
    k.zeile("exec ./lsh", 150_000_000)
    k.zeile('set prompt="c> "')
    k.zeile("set path=(/tmp /bin /usr/bin /mnt)")
    k.zeile("sleep 3000", 100_000_000)
    k.strg("z")
    k.zeile("logout")
    k.bilder["logout_warnt"] = g.bild()     # no command in between: the second logout has to follow directly
    k.zeile("logout", 60_000_000)
    g.warte("login:", 3_000_000_000)
    g.laufe(50_000_000)
    k.zeile("root", 300_000_000)
    k.sh("neu")
    k.zeile("cat")
    k.zeile("abc")
    k.strg("z", 80_000_000)
    k.sh("neu_eof")
    k.zeile("cat")
    k.strg("c", 80_000_000)
    k.zeile("/tmp/ps", 200_000_000)
    k.sh("neu_int")
    # ---- adb names the new signals
    k.zeile("cd /mnt")
    g.tippe("/tmp/adb /tmp/ab\r")
    g.laufe(200_000_000)
    k.zeile(":r", 300_000_000)
    k.bilder["adb"] = g.bild()
    k.zeile("$q", 100_000_000)
    k.sh("adb_ende")


def _sitzung_kurz(k):
    """notify (the message comes without a command), suspend (of a csh under csh), ps with a pipeline, suspend under sh"""
    g = k.g
    k.zeile("./csh", 120_000_000)
    k.zeile('set prompt="c> "')
    k.zeile("set path=(/tmp /bin /usr/bin /mnt)")
    k.zeile("sleep 10 &")
    g.laufe(300_000_000)
    k.bilder["still"] = g.bild()            # without notify: nothing until the next command
    k.csh("danach")
    k.zeile("sleep 10 &")
    k.zeile("notify %1")
    g.laufe(300_000_000)
    k.bilder["sofort"] = g.bild()
    k.csh("weiter")
    k.zeile("./csh", 120_000_000)
    k.zeile('set prompt="i> "')
    k.zeile("suspend", 100_000_000)
    k.zeile("jobs")
    k.csh("angehalten")
    k.zeile("fg", 100_000_000)
    k.zeile('echo in"ne"n')
    k.zeile("exit", 100_000_000)
    k.zeile("jobs")
    k.csh("zurueck")
    # ---- ps shows every member of a pipeline, once
    k.zeile("sleep 3000 | cat &", 100_000_000)
    k.zeile("ps", 200_000_000)
    k.csh("ps_pipe")
    k.zeile('ps ""', 200_000_000)      # the user branch: ps never names user 0, the empty name matches it
    k.csh("ps_user")
    k.zeile("kill %1", 100_000_000)
    k.csh("ps_ende")
    # ---- suspend in the csh under sh (nobody could continue it); last step: a hang ends the session here
    k.zeile("suspend", 100_000_000)
    k.csh("susp_sh")


def _lauf_konsole(ablage, programme, ordner, schritte):
    """boot, log in, run `schritte`(Konsole) -> Konsole with the screens (also written to ordner/bilder.txt)"""
    kern = ovhilfe.kern()
    import seriell_lauf as S
    dateien = {n: programme[n] for n in ("csh", "lsh")}
    dateien["termcap"] = (T / "termlib" / "termcap").read_bytes()
    dateien["f.txt"] = b"alpha\nbravo\ncharlie\ndelta\n"
    with open(kern, "rb") as f:
        kernel = f.read()

    class Gast(S.Gast):
        def _bauen(self):
            S.Gast._bauen(self)
            # one work disk holds about 230 KB: ex and adb go to the /tmp disk
            _dazu(self.pfade["A"], ablage, dict({n: programme[n] for n in ("adb", "ab", "sleep", "ps")}, vi=programme["ex"]))

    g = Gast(os.path.join(ablage, ordner), kernel, dateien, em="em1024+mapper")
    k = Konsole(g)
    try:
        g.boot()
    except S.Fehlt as e:
        pytest.skip(str(e))
    try:
        g.anmelden()
        schritte(k)
        k.ende = ""
    except TimeoutError as e:
        k.ende = str(e)
    finally:
        with open(os.path.join(ablage, ordner, "bilder.txt"), "w") as f:
            for n, b in k.bilder.items():
                f.write("=== %s\n%s\n" % (n, "\n".join(z.rstrip() for z in b.split("\n"))))
            f.write("=== last screen\n%s\n" % g.bild())
        g.ende()
    return k


@pytest.fixture(scope="module")
def sitzung(ablage, programme):
    return _lauf_konsole(ablage, programme, "gast", _sitzung)


@pytest.fixture(scope="module")
def kurz(ablage, programme):
    return _lauf_konsole(ablage, programme, "kurz", _sitzung_kurz)


def _bild(sitzung, name, seit=None):
    """the screen kept under name; with `seit` only the lines after the mark of that step"""
    assert name in sitzung.bilder, "the session ended before %s: %s" % (name, sitzung.ende)
    b = "\n".join(z.rstrip() for z in sitzung.bilder[name].split("\n"))
    if seit:
        m = re.findall(r"(?m)^km\d+$", _bild(sitzung, seit))
        assert m and m[-1] in b, (name, b)
        b = b[b.rindex(m[-1]) + len(m[-1]):]
    return b


gast = pytest.mark.gast


@gast
def test_gast_anhalten_jobs(sitzung):
    assert "Stopped" in _bild(sitzung, "halt", "start")
    b = _bild(sitzung, "jobs_halt", "halt")
    assert re.search(r"\[1\] +\+ +Stopped +sleep 3000", b), b
    assert re.search(r"(?m)stp\*? .*sleep 3000", b), b


@gast
def test_gast_bg_fg_int(sitzung):
    b = _bild(sitzung, "bg", "jobs_halt")
    assert re.search(r"\[1\] +sleep 3000 &", b) and re.search(r"Running +sleep 3000", b), b
    b = _bild(sitzung, "fg_int", "bg")
    assert re.search(r"(?m)^sleep 3000", b) and "Running" not in b and "Stopped" not in b, b


@gast
def test_gast_kill_stop(sitzung):
    b = _bild(sitzung, "kill", "fg_int")
    assert re.search(r"Terminated +sleep 3000", b), b
    assert re.search(r"Stopped \(signal\) +sleep 3000", _bild(sitzung, "stop", "kill")), sitzung.bilder["stop"]
    assert re.search(r"Terminated +sleep 3000", _bild(sitzung, "stop_kill", "stop")), sitzung.bilder["stop_kill"]


@gast
def test_gast_pipeline(sitzung):
    b = _bild(sitzung, "pipe_halt", "stop_kill")
    assert re.search(r"Stopped +\( sleep 30; .*\| cat", b), b
    assert "pfeife" not in b
    assert "pfeife" in _bild(sitzung, "pipe_fg", "pipe_halt")


@gast
def test_gast_hintergrund_lesen_und_dateiende(sitzung):
    b = _bild(sitzung, "ttin", "pipe_fg")
    assert re.search(r"Stopped \(tty input\) +cat", b), b
    b = _bild(sitzung, "eof", "ttin")
    assert b.count("hallo") == 2 and "Stopped" not in b, b


@gast
def test_gast_sh_unter_csh(sitzung):
    b = _bild(sitzung, "sh_eof", "eof")
    assert b.count("drin") == 2, b                          # ^D ends cat, not sh
    assert "Stopped" in _bild(sitzung, "sh_halt", "eof")
    assert re.search(r"(?m)ENDE\d\d", _bild(sitzung, "sh_fg", "sh_halt"))
    b = _bild(sitzung, "sh_ende", "sh_halt")
    assert "Stopped" not in b.split("fg")[-1], b


@gast
def test_gast_vi(sitzung):
    b = _bild(sitzung, "vi_halt")           # vi redraws the screen: the marks before it are gone
    assert re.search(r"Stopped +/tmp/vi f\.txt", b), b
    assert "neualpha" in _bild(sitzung, "vi_fg") and "charlie" in _bild(sitzung, "vi_fg")
    b = _bild(sitzung, "vi_ende")
    assert re.search(r"(?m)^c> cat f\.txt\nneualpha\nbravo\ncharlie\ndelta$", b), b


@gast
def test_gast_terminal_nach_csh(sitzung):
    assert re.search(r"(?m)ENDE\d\d", _bild(sitzung, "zurueck"))
    b = _bild(sitzung, "sh_wieder")
    assert b.split("ENDE")[-2].count("nochmal") == 2, b      # ^Z ends cat again


@gast
def test_gast_abmelden_und_neu(sitzung):
    b = _bild(sitzung, "logout_warnt")
    assert "stopped jobs" in b, b
    b = _bild(sitzung, "neu_eof")
    assert b.split("ENDE")[-2].count("abc") == 2, b
    b = _bild(sitzung, "neu_int")
    assert "sleep 3000" not in b.split("/tmp/ps")[-1], b


@gast
def test_gast_adb_signalname(sitzung):
    assert "tty stop" in _bild(sitzung, "adb"), sitzung.bilder["adb"]


@gast
def test_gast_notify(kurz):
    assert "Done" not in _bild(kurz, "still").split("sleep 10 &")[-1], kurz.bilder["still"]
    assert re.search(r"Done +sleep 10", _bild(kurz, "danach")), kurz.bilder["danach"]
    b = _bild(kurz, "sofort").split("notify %1")[-1]
    assert re.search(r"Done +sleep 10", b), kurz.bilder["sofort"]


@gast
def test_gast_suspend(kurz):
    b = _bild(kurz, "angehalten", "weiter")
    assert re.search(r"Stopped[^\n]*\./csh", b.split("jobs")[-1]), b
    b = _bild(kurz, "zurueck", "angehalten")
    assert re.search(r"(?m)^innen$", b) and "Stopped" not in b, b


@gast
@pytest.mark.parametrize("name,vorher", [("ps_pipe", "zurueck"), ("ps_user", "ps_pipe")])
def test_gast_ps_pipeline(kurz, name, vorher):
    b = _bild(kurz, name, vorher)
    for cmd in ("sleep 3000", "cat"):
        assert len(re.findall(r"(?m)\d+k .* %s *$" % cmd, b)) == 1, (cmd, b)
    pids = re.findall(r"(?m)(\d+) [A-Za-z]{3}[* ]\S*\s+\d+k", b)
    assert len(pids) >= 4 and len(pids) == len(set(pids)), b


@gast
def test_gast_suspend_unter_sh(kurz):
    b = _bild(kurz, "susp_sh", "ps_ende")
    assert "Can't suspend: no job control in the parent shell" in b, b
