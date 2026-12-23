"""Plan 67 H1/H2: guest runs and the kernel build on the GIDE hard disk (tools/plus/hdrun.py, gastbau.py).

  test_einzel_makefile*, test_skript, test_auswerten*, test_optionen, test_weg*, test_baukernel_fehlt, test_programm_cache   host
  test_probe               guest: files in, commands, results out (the acceptance of H1)
  test_fehler_im_gast      guest, counter-test: a failing command raises HdRunError with the command and its output
  test_haenger             guest, counter-test: a guest that does not come back raises HdRunError
  test_bau_bytegleich      guest, long, only with K1520_PLUS=1: the build on the hard disk gives the bytes of the floppy build

The guest tests need the emulator and the CP/M tool chain; G5_PROGRAMME=<dir> keeps the guest-built programs of the image.
"""
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import gastbau  # noqa: E402
import hdrun  # noqa: E402

gast = pytest.mark.gast


# ------------------------------------------------------------------------------------------------------------------ host

def test_einzel_makefile():
    texte = gastbau.makefiles()
    t = gastbau.einzel_makefile(texte)
    objs = re.search(r"^OBJS = (.*)$", t, re.M).group(1).split()
    for o in objs:
        assert len(re.findall(r"^%s:" % re.escape(o), t, re.M)) == 1, o
    assert len(re.findall(r"^SRC = ", t, re.M)) == 1 and len(re.findall(r"^CFLAGS = ", t, re.M)) == 1
    assert not re.search(r"^objs\d:", t, re.M) and "cat /dev/null" not in t
    erstes = next(z for z in t.splitlines() if re.match(r"[\w.]+:", z))
    assert erstes.startswith("mutos_1216:"), "the default target"
    # every command line of the three makefiles is in the single one, unchanged
    for name, quelle in zip(gastbau.MAKEDATEIEN, texte):
        for z in quelle.splitlines():
            if z.startswith("\t") and z != "\tcat /dev/null":
                assert z in t.splitlines(), (name, z)


def test_einzel_makefile_abweichendes_src():
    mk1, mk2, haupt = gastbau.makefiles()
    with pytest.raises(gastbau.Fehler):
        gastbau.einzel_makefile([mk1.replace("SRC = /mnt", "SRC = /x"), mk2, haupt])


def test_skript():
    s = hdrun.skript(["a >x", "(cd /tmp; b) 2>&1"]).splitlines()
    assert "a >x || { echo 1 >/h/fail; exit 1; }" in s and "(cd /tmp; b) 2>&1 || { echo 2 >/h/fail; exit 1; }" in s
    assert s[-1] == "echo ok >/h/ok"
    with pytest.raises(ValueError):
        hdrun.skript(["a\nb"])


class _Fs:
    def __init__(self, dateien):
        self.dateien = dateien

    def walk(self):
        return {p: p for p in self.dateien}

    def data(self, p):
        return self.dateien[p]


def test_auswerten():
    ok = {"/h/ok": b"ok\n", "/tmp/a": b"A"}
    assert hdrun.auswerten(_Fs(ok), ["x"], ["a", "b"], "") == {"a": b"A", "b": None}


@pytest.mark.parametrize("dateien, haenger, text", [
    ({"/h/fail": b"2\n", "/tmp/make.log": b"*** Error code 1\n"}, None, r"command 2 failed: zwei(.|\n)*Error code 1"),
    ({}, None, "did not finish"),
    ({"/h/ok": b"ok\n"}, {"grund": "cap", "muster": "HDRUN-END"}, "did not finish the commands .cap"),
])
def test_auswerten_fehler(dateien, haenger, text):
    with pytest.raises(hdrun.HdRunError, match=text):
        hdrun.auswerten(_Fs(dateien), ["eins", "zwei"], ["make.log"], "screen", haenger)


@pytest.mark.parametrize("args, text", [
    (["bauen", "--arbeit", "x", "--platte", "--diskette"], "not allowed with"),
    (["bauen", "--arbeit", "x", "--diskette", "--baukernel", "k"], "--diskette"),
    (["fixpunkt", "--arbeit", "x", "--k1", "k"], "needs --diskette"),
])
def test_optionen(args, text, capsys):
    with pytest.raises(SystemExit) as e:
        gastbau.main(args)
    assert e.value.code == 2
    assert text in capsys.readouterr().err


@pytest.mark.parametrize("schalter, platte", [([], True), (["--platte"], True), (["--diskette"], False)])
@pytest.mark.parametrize("cmd", ["bauen", "fixpunkt"])
def test_weg(cmd, schalter, platte, monkeypatch):
    """without a switch the hard disk, --diskette the floppies"""
    rufe = []
    for name, wert in (("bauen", {}), ("bauen_platte", {}), ("fixpunkt", True), ("fixpunkt_platte", True)):
        monkeypatch.setattr(gastbau, name, lambda *a, n=name, w=wert, **k: rufe.append(n) or w)
    monkeypatch.setattr(gastbau, "pruefen", lambda erg: [])
    monkeypatch.setattr(gastbau.gast_as, "pruefe_hilfsmittel", lambda: None)
    assert gastbau.main([cmd, "--arbeit", "x"] + schalter) == 0
    assert rufe == [cmd + "_platte" if platte else cmd]


def test_baukernel_fehlt(tmp_path, monkeypatch, capsys):
    """no silent change to floppies: the message names --diskette and the exit status is a failure, not a skip"""
    monkeypatch.setattr(gastbau.gast_as, "pruefe_hilfsmittel", lambda: None)
    monkeypatch.setattr(gastbau.emu, "fehlt", lambda: False)
    monkeypatch.setattr(gastbau.cpa, "fehlt", lambda **k: False)
    monkeypatch.setattr(hdrun, "BAUKERNEL", str(tmp_path / "keiner"))
    assert gastbau.main(["bauen", "--arbeit", str(tmp_path / "a")]) == 1
    out = capsys.readouterr().out
    assert "keiner is missing" in out and "--diskette" in out


def test_programm_cache(tmp_path, monkeypatch):
    """built once, shared, and named after the sources"""
    gebaut = []

    def programme(ordner):
        gebaut.append(ordner)
        for n in hdrun.BAU.NEU:
            (tmp_path / "a" / "programme" / (n + ".bin")).write_bytes(n.encode())

    monkeypatch.setattr(hdrun.BAU, "programme", programme)
    monkeypatch.setattr(hdrun, "WURZEL", str(tmp_path))
    erst = hdrun.programm_cache(str(tmp_path / "a"))
    assert hdrun.programm_cache(str(tmp_path / "b")) == erst and len(gebaut) == 1
    assert sorted(os.listdir(erst)) == sorted(n + ".bin" for n in hdrun.BAU.NEU)


# ----------------------------------------------------------------------------------------------------------------- guest

def _lauf(*args, **kw):
    try:
        return hdrun.lauf(*args, **kw)
    except hdrun.Fehlt as e:
        pytest.skip(str(e))


@gast
def test_probe(tmp_path):
    try:
        assert hdrun.probe(str(tmp_path)) == 0
    except hdrun.Fehlt as e:
        pytest.skip(str(e))


@gast
def test_fehler_im_gast(tmp_path):
    with pytest.raises(hdrun.HdRunError) as e:
        _lauf(str(tmp_path), {"mnt/x.c": "main() { int; }}\n"},
              ["echo eins >a", "cc -c /mnt/x.c >cc.log 2>&1", "echo drei >c"], ["a", "c", "cc.log"])
    m = str(e.value)
    assert "guest command 2 failed: cc -c /mnt/x.c" in m and "--- /tmp/cc.log" in m and "x.c" in m.split("/tmp/cc.log")[1], m


@gast
def test_haenger(tmp_path):
    """`cat` without a file waits for the console for ever: the cap of the run ends it with a message."""
    with pytest.raises(hdrun.HdRunError, match="did not finish"):
        _lauf(str(tmp_path), {}, ["cat >a"], ["a"], frist=600_000_000)


@gast
def test_bau_bytegleich(tmp_path):
    if not os.environ.get("K1520_PLUS"):
        pytest.skip("long: set K1520_PLUS=1")
    for name, extra in (("platte", []), ("diskette", ["--diskette"])):
        r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py"), "bauen", "--arbeit",
                            str(tmp_path / name)] + extra, capture_output=True, text=True, timeout=7200)
        if r.returncode == 77:
            pytest.skip(r.stdout[-500:])
        assert r.returncode == 0, (name, r.stdout[-3000:], r.stderr[-3000:])
    for n in ("lk", "mutos_1216"):
        assert (tmp_path / "platte" / n).read_bytes() == (tmp_path / "diskette" / n).read_bytes(), n
