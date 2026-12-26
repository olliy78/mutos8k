"""Plan 68 M4d: tools/userspace/ovbau.py uses the objects of an earlier run again (host only, no guest).

The cache entry of a module is named by source, included headers, switches and tools; here the guest run is replaced by
made-up objects."""
import re
import sys

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
import ovbau  # noqa: E402


def lauf(cache):
    """-> (files, commands, names of the modules that would be compiled); stores made-up objects for them."""
    d, b, rueck, neu = ovbau.dateien(["ex"], str(cache))
    assert set(neu) <= set(rueck)
    ovbau.speichern({n: n.encode("ascii") for n in neu}, neu)
    return d, b, sorted(n.split("/")[-1][:-2] for n in neu)


def test_unveraendertes_wird_nicht_uebersetzt(tmp_path):
    d, b, alle = lauf(tmp_path)
    assert "ex_tty" in alle and "termcap" in alle and len(alle) > 25
    assert any("/h/cpp" in z for z in b)
    d, b, neu = lauf(tmp_path)
    assert neu == []
    assert d["tmp/o/ex/ex_tty.o"] == b"o/ex/ex_tty.o"
    assert not any("sh /h/" in z or "/h/cpp" in z for z in b), b
    assert any(z.startswith("/tmp/ldn ") for z in b)


def test_quelle_kopf_schalter(tmp_path, monkeypatch):
    lauf(tmp_path)
    echt = ovbau.quellen

    def geaendert(datei):
        def q(name, k):
            f, blob = echt(name, k)
            f[datei] += b"/* x */\n"
            return f, blob
        return q

    monkeypatch.setattr(ovbau, "quellen", geaendert("ex_tty.c"))
    assert lauf(tmp_path)[2] == ["ex_tty"]
    monkeypatch.setattr(ovbau, "quellen", geaendert("ex_vis.h"))     # included by the visual modules only
    neu = lauf(tmp_path)[2]
    assert "ex_vmain" in neu and "ex_addr" not in neu and "termcap" not in neu, neu
    monkeypatch.setattr(ovbau, "quellen", echt)
    lesen = ovbau.lesen

    def ohne_o(p):
        t = lesen(p)
        return re.sub(rb'("noopt": \[\s*)"ex_io"', rb'\1"ex_re"', t) if str(p).endswith("ovbau.json") else t

    monkeypatch.setattr(ovbau, "lesen", ohne_o)     # ex_io now with -O, ex_re without
    assert lauf(tmp_path)[2] == ["ex_io", "ex_re"]
