"""Plan 72 H2: host build of the kernel (gastbau.py bauen --host) and the store of finished kernels (tools/plus/kernelablage.py).

Host: the key and the store with a stand-in for the build itself (no emulator needed), the command line.
Guest marker (needs the emulator project, about 2 minutes): real host builds against the store."""
import hashlib
import os
import subprocess
import sys
import threading
import time

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import emu  # noqa: E402
import gastbau  # noqa: E402
import hostbau  # noqa: E402
import kernelablage  # noqa: E402

gast = pytest.mark.gast


@pytest.fixture
def ablage(tmp_path, monkeypatch):
    monkeypatch.setenv("MUTOS_KERNELABLAGE", str(tmp_path / "ablage"))
    monkeypatch.delenv("MUTOS_ABLAGE", raising=False)
    monkeypatch.delenv("MUTOS_ABLAGE_MB", raising=False)
    return tmp_path / "ablage"


@pytest.fixture
def modell(tmp_path, monkeypatch, ablage):
    """hostbau.bauen() without emulator: a root tree, one tool file, and a builder that only counts"""
    root = tmp_path / "root"
    (root / "bin").mkdir(parents=True)
    (root / "bin" / "ld").write_bytes(b"ld 1")
    werkzeug = tmp_path / "z8000.cpp"
    werkzeug.write_bytes(b"core 1")
    monkeypatch.setattr(hostbau, "werkzeuge", lambda: [str(werkzeug)])
    monkeypatch.setattr(hostbau.emu, "emulator", lambda: str(tmp_path / "emu"))
    monkeypatch.setattr(hostbau.m8krun, "programm", lambda *a: "m8krun")
    bauten = []

    def bau(obj, r, wurzel, dateien, ausfuehrbar, parallel):
        bauten.append(1)
        time.sleep(0.3)
        k = b"".join(dateien[p] for p in sorted(dateien))
        return {"mutos_1216": k, "lk": b"lk" + k, "log": "log", "dauer": 0.3, "abgelegt": False, "schluessel": None}

    monkeypatch.setattr(hostbau, "_bauen", bau)

    class M:
        pass
    m = M()
    m.bauten, m.root, m.werkzeug = bauten, root, werkzeug
    m.dateien = {"mnt/slp.c": b"slp 1", "mnt/param.h": b"param 1", "mnt/Makefile": b"OBJS = slp.o", "usr/bin/xcc": b"xcc 1"}
    m.bauen = lambda arbeit="a", ziel="em256", **kw: hostbau.bauen(
        str(tmp_path / arbeit), ziel, root=str(root), sources=(dict(m.dateien), ["usr/bin/xcc"]), ablage=kw.get("ablage", True))
    return m


def test_treffer(modell):
    a, b = modell.bauen(), modell.bauen("b")
    assert len(modell.bauten) == 1 and b["abgelegt"] and not a["abgelegt"]
    assert (a["mutos_1216"], a["lk"], a["log"]) == (b["mutos_1216"], b["lk"], b["log"])


@pytest.mark.parametrize("was", ["quelle", "header", "makefile", "werkzeug_im_gast", "platte", "m8krun", "ziel"])
def test_aenderung_baut_neu(modell, was):
    modell.bauen()
    ziel = "em256"
    if was in ("quelle", "header", "makefile", "werkzeug_im_gast"):
        p = {"quelle": "mnt/slp.c", "header": "mnt/param.h", "makefile": "mnt/Makefile", "werkzeug_im_gast": "usr/bin/xcc"}[was]
        modell.dateien[p] += b"2"
    elif was == "platte":
        (modell.root / "bin" / "ld").write_bytes(b"ld 2")
    elif was == "m8krun":
        modell.werkzeug.write_bytes(b"core 2")
    else:
        ziel = "em1024"
    assert not modell.bauen("b", ziel)["abgelegt"]
    assert len(modell.bauten) == 2


@pytest.mark.parametrize("schaden", ["inhalt", "fehlt", "summen"])
def test_beschaedigter_eintrag(modell, ablage, schaden):
    a = modell.bauen()
    d = ablage / a["schluessel"]
    if schaden == "inhalt":
        (d / "mutos_1216").write_bytes(a["mutos_1216"][:-1] + b"?")
    elif schaden == "fehlt":
        (d / "lk").unlink()
    else:
        (d / kernelablage.SUMMEN).write_text("{")
    b = modell.bauen("b")
    assert not b["abgelegt"] and b["mutos_1216"] == a["mutos_1216"] and len(modell.bauten) == 2
    assert modell.bauen("c")["abgelegt"], "the rebuilt entry is stored again"


def test_gleichzeitig(modell, ablage):
    aus = []
    faeden = [threading.Thread(target=lambda n=n: aus.append(modell.bauen("p%d" % n))) for n in range(4)]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join()
    assert len(aus) == 4 and len({e["mutos_1216"] for e in aus}) == 1
    assert len(modell.bauten) == 1, "the others wait for the one builder"
    assert [n for n in os.listdir(ablage) if n.startswith(".")] == []


def test_abschalten(modell, ablage, monkeypatch):
    modell.bauen()
    assert not modell.bauen("b", ablage=False)["abgelegt"]
    monkeypatch.setenv("MUTOS_ABLAGE", "0")
    assert not modell.bauen("c")["abgelegt"]
    assert len(modell.bauten) == 3


def test_groessengrenze_und_leeren(ablage, monkeypatch):
    monkeypatch.setenv("MUTOS_ABLAGE_MB", "0.0025")          # two entries of 1000 B and their lists
    for i, k in enumerate(("a" * 64, "b" * 64, "c" * 64)):
        kernelablage.ablegen(k, {"mutos_1216": bytes(1000)})
        os.utime(ablage / k, (i + 1000, i + 1000))
    kernelablage.aufraeumen()
    assert [k[0] for _, _, k in kernelablage.eintraege()] == ["b", "c"]
    assert kernelablage.leeren() == 2 and kernelablage.eintraege() == []


def test_schalter_gastbau(monkeypatch):
    monkeypatch.delenv("MUTOS_GASTBAU", raising=False)
    assert gastbau.weg_argumente() == ["--host"]
    monkeypatch.setenv("MUTOS_GASTBAU", "1")
    assert gastbau.weg_argumente() == []


def test_fixpunkt_vergleich_mit_dem_host(tmp_path, monkeypatch):
    """the comparison of `fixpunkt` is red when lk or the kernel file differ, and it builds without the store"""
    aufrufe = []

    def host(arbeit, parallel=None, ablage=True):
        aufrufe.append(ablage)
        return {"lk": b"L", "mutos_1216": b"K"}

    monkeypatch.setattr(gastbau, "bauen_host", host)
    assert gastbau.hostvergleich(str(tmp_path), {"lk": b"L", "mutos_1216": b"K"}) == []
    assert len(gastbau.hostvergleich(str(tmp_path), {"lk": b"L", "mutos_1216": b"k"})) == 1
    assert len(gastbau.hostvergleich(str(tmp_path), {"lk": b"l", "mutos_1216": None})) == 2
    assert aufrufe == [False] * 3


@pytest.mark.parametrize("fehlt,status", [(True, 77), (False, 1)])
def test_ohne_m8krun(tmp_path, monkeypatch, capsys, fehlt, status):
    """no emulator project: skip status; m8krun does not compile: failure.  Never a build in the guest instead."""
    import m8krun
    def nicht(*a):
        raise m8krun.Fehlt("build of m8krun failed: test")
    def gastlauf(*a, **k):
        raise AssertionError("built in the guest")
    monkeypatch.setattr(m8krun, "programm", nicht)
    monkeypatch.setattr(gastbau.emu, "fehlt", lambda: fehlt)
    monkeypatch.setattr(gastbau.gast_as, "pruefe_hilfsmittel", lambda: None)
    monkeypatch.setattr(gastbau, "bauen", gastlauf)
    monkeypatch.setattr(gastbau, "bauen_platte", gastlauf)
    assert gastbau.main(["bauen", "--host", "--arbeit", str(tmp_path)]) == status
    assert ("m8krun failed" in capsys.readouterr().out) != fehlt


@pytest.mark.parametrize("args", [["bauen", "--arbeit", "x", "--host", "--diskette"], ["fixpunkt", "--arbeit", "x", "--host"],
                                  ["bauen", "--arbeit", "x", "--ohne-ablage"], ["bauen", "--arbeit", "x", "--host", "--baukernel", "k"]])
def test_aufruf_abgelehnt(args):
    with pytest.raises(SystemExit):
        gastbau.main(args)


# ---------------------------------------------------------------------------------------------------------------- real builds

def _start(arbeit, *args):
    return subprocess.Popen([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py"), "bauen", "--host",
                             "--arbeit", str(arbeit)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def _ende(p):
    aus = p.communicate(timeout=1800)[0]
    assert p.returncode == 0, aus[-4000:]
    return aus


def _kern(d):
    with open(os.path.join(str(d), "mutos_1216"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@gast
def test_gast_echte_bauten(tmp_path, ablage):
    """two builds at the same time with an empty store: one builds, one takes; variant and parameter are keys of their own"""
    if emu.fehlt():
        pytest.skip("emulator missing")
    paar = [_start(tmp_path / n) for n in ("a", "b")]
    aus = [_ende(p) for p in paar]
    assert sum("taken from the kernel store" in t for t in aus) == 1, aus
    assert _kern(tmp_path / "a") == _kern(tmp_path / "b")
    aus = _ende(_start(tmp_path / "a"))                    # again in the same folder
    assert "taken from the kernel store" in aus
    for d, args in (("v", ["--var", "f8"]), ("p", ["--ziel", "em1024", "--param", "NBUF=32"]), ("q", ["--ziel", "em1024"])):
        assert "taken from the kernel store" not in _ende(_start(tmp_path / d, *args)), d
    assert len({_kern(tmp_path / d) for d in "avpq"}) == 4
    assert len(kernelablage.eintraege()) == 4
