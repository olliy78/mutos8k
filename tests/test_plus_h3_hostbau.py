"""Plan 72 H3: the programs of MUTOS-plus are built under m8krun on the host (tools/userspace/uspace.py: befehle_lauf,
platte_lauf, gast_bauen), with the same commands and tool disks as in the guest.

  the choice    mutos-plus: host; mutos8000: guest unless --host; MUTOS_GASTBAU=1 forces the guest
  equal         checked-in builds come out byte by byte -- and do NOT with the other libc.a / c1 (the counter-check)
  errors        a compiler error gives no binary but its messages, a shell that does not end raises
Skipped without the emulator project."""
import os
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

for _p in ("tools/userspace", "tools/plus", "tools/kernel", "tools/m8krun"):
    sys.path.insert(0, str(PROJECT_ROOT / _p))

import erg as E          # noqa: E402
import hostbau           # noqa: E402
import m8krun            # noqa: E402
import pipeline as P     # noqa: E402
import uspace as U       # noqa: E402

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="plan 72 H3 builds the programs of MUTOS-plus")


@pytest.fixture
def host(monkeypatch):
    """the host way, as the default of mutos-plus; skips without emulator, disks or compiler"""
    monkeypatch.delenv("MUTOS_GASTBAU", raising=False)
    monkeypatch.setattr(U, "HOST_ERZWUNGEN", False)
    for var in ("MUTOS_USR_DISK", "MUTOS_CMD_DISK", "MUTOS_ROOT_DISK", "MUTOS_USR_C2"):
        monkeypatch.delenv(var, raising=False)
    try:
        U.pruefe()
        U.emu.build()
        m8krun.programm()
    except (U.Fehlt, m8krun.Fehlt) as e:
        pytest.skip(str(e))


def lies(p):
    with open(p, "rb") as f:
        return f.read()


def bau(tmp_path, name, geliefert, monkeypatch):
    """erg program `name` built by gast_bauen; geliefert: with the delivered libc.a and c1 (erg._plus_usr), else the shipped"""
    import gast_as
    monkeypatch.setattr(gast_as, "disk", gast_as.disk)        # _plus_usr redirects it
    monkeypatch.setattr(E, "_PLUS_USR", [] if geliefert else ["shipped"])
    E._plus_usr(str(tmp_path / "usr"))
    q, koepfe = E.quellen(name)
    return U.gast_bauen(str(tmp_path), {name: q}, koepfe, flags=E.konfig(name)["flags"], log=lambda *x: None)[name]


def mit_libc_zeile(name):
    return " libc " in " " + lies(E.pfad(name, "fertig", name + ".quelle")).decode().replace("\n", " ") + " "


@pytest.mark.parametrize("system, gastbau, erzwungen, host_", [
    ("plus", None, False, True), ("plus", "1", False, False), ("plus", "1", True, False),
    ("mutos8000", None, False, False), ("mutos8000", None, True, True), ("mutos8000", "1", True, False)])
def test_wahl(monkeypatch, system, gastbau, erzwungen, host_):
    monkeypatch.setenv("MUTOS_SYSTEM", system)
    monkeypatch.delenv("MUTOS_GASTBAU", raising=False)
    if gastbau:
        monkeypatch.setenv("MUTOS_GASTBAU", gastbau)
    monkeypatch.setattr(U, "HOST_ERZWUNGEN", erzwungen)
    assert U.host_weg() is host_


@pytest.mark.parametrize("main, args", [(P.main, ["bau", "date"]), (E.main, ["stand", "yes"])])
def test_schalter_host(monkeypatch, main, args):
    """--host reaches uspace, and a call without it takes it back"""
    monkeypatch.setattr(U, "HOST_ERZWUNGEN", False)
    monkeypatch.setattr(P, "cmd_bau", lambda n, a: {})
    main(args + ["--host"])
    assert U.HOST_ERZWUNGEN
    main(args)
    assert not U.HOST_ERZWUNGEN


def test_keine_gastsitzung(host, monkeypatch, tmp_path):
    """on the host way neither the floppy session nor the hard disk session of the emulator is started"""
    import gast_as
    import hdrun

    def nein(*a, **k):
        raise AssertionError("guest session started")
    monkeypatch.setattr(gast_as, "gast_befehle", nein)
    monkeypatch.setattr(hdrun, "lauf", nein)
    r = U.befehle_lauf(str(tmp_path / "d"), {"a.txt": "AAA\n"}, ["cat /mnt/a.txt >/tmp/a"], ["a", "fehlt"])
    assert r == {"a": b"AAA\n", "fehlt": None}
    r = U.platte_lauf(str(tmp_path / "p"), {"h/x/a.txt": "BBB\n"}, ["cat /h/x/a.txt >a"], ["a"])
    assert r == {"a": b"BBB\n"}


@pytest.mark.parametrize("name, geliefert", [
    ("yes", False),        # built before plan 71 A3, shipped libc.a
    ("sleep", True),       # linked with the delivered libc.a (libc line in the .quelle)
    ("vmake", True),       # many modules, a yacc grammar
    ("sort", False)])
def test_wie_eingecheckt(host, monkeypatch, tmp_path, name, geliefert):
    """the host build equals the checked-in binary; with the OTHER libc.a / c1 it does not (counter-check)"""
    assert E.fertig_stand(name) == "aktuell"
    assert mit_libc_zeile(name) == geliefert
    soll = lies(E.pfad(name, "fertig", name + ".bin"))
    r = bau(tmp_path / "richtig", name, geliefert, monkeypatch)
    assert r["bin"] == soll, r["err"]
    monkeypatch.undo()
    monkeypatch.setattr(U, "HOST_ERZWUNGEN", True)
    r = bau(tmp_path / "falsch", name, not geliefert, monkeypatch)
    assert r["bin"] and r["bin"] != soll


def test_platte_wie_eingecheckt(host, tmp_path):
    """the hard disk way (--hd) on the host has the delivered libc.a of the image"""
    q, koepfe = E.quellen("sleep")
    r = U.gast_bauen(str(tmp_path), {"sleep": q}, koepfe, flags=E.konfig("sleep")["flags"], hd=True, log=lambda *x: None)
    assert r["sleep"]["bin"] == lies(E.pfad("sleep", "fertig", "sleep.bin")), r["sleep"]["err"]


@pytest.mark.parametrize("hd", [False, True])
def test_syntaxfehler(host, tmp_path, hd):
    """the broken program has no binary but the compiler's messages; the good one next to it is built"""
    r = U.gast_bauen(str(tmp_path), {"kaputt": "main() { int; }}\n", "gut": "main() { return(0); }\n"}, hd=hd,
                     log=lambda *x: None)
    assert r["kaputt"]["bin"] is None and "kaputt.c" in r["kaputt"]["err"], r["kaputt"]
    assert r["gut"]["bin"]


def test_abbruch_wird_gemeldet(host, tmp_path):
    """a shell that does not reach the end of the commands raises, and gast_bauen hands the exception of a thread on"""
    with pytest.raises(hostbau.Fehler):
        U.befehle_lauf(str(tmp_path / "a"), {}, ["exit 0"], ["x"])
    alt = U.befehle_lauf

    def kaputt(*a, **k):
        raise hostbau.Fehler("boom")
    U.befehle_lauf = kaputt
    try:
        with pytest.raises(hostbau.Fehler, match="boom"):
            U.gast_bauen(str(tmp_path / "b"), {"a": "main(){}\n"}, log=lambda *x: None)
    finally:
        U.befehle_lauf = alt


def test_ohne_emulator(monkeypatch, tmp_path):
    """a missing emulator project is Fehlt (exit 77), never a guest build in its place"""
    monkeypatch.delenv("MUTOS_GASTBAU", raising=False)

    def fehlt(*a, **k):
        raise m8krun.Fehlt("emulator project")
    monkeypatch.setattr(hostbau, "diskette", fehlt)
    with pytest.raises(U.Fehlt):
        U.befehle_lauf(str(tmp_path), {}, [], [])


def test_yacc(host, tmp_path):
    """yacc under m8krun (erg_yacc.py) gives the checked-in expr.c again"""
    q = {"bin/yacc": lies(E.pfad("yacc", "fertig", "yacc.bin")), "lib/yaccpar": lies(E.pfad("yacc", "yaccpar")),
         "expr.y": lies(E.pfad("expr", "expr.y"))}
    r = U.befehle_lauf(str(tmp_path), q, ["cat /v7/expr.y >/tmp/expr.y;cd /tmp;PATH=/v7/bin:/bin:/usr/bin yacc expr.y;cd /v7"],
                       ["y.tab.c"], ausfuehrbar=("bin/yacc",), mnt="/v7")
    soll = lies(E.pfad("expr", "expr.c")).replace(b"\r", b"")
    assert r["y.tab.c"] and soll.endswith(r["y.tab.c"].replace(b"\r", b""))


@pytest.mark.parametrize("name", ["cc", "ed"])
def test_e810(host, tmp_path, name):
    """E810 programs (tools/plus/e810bau.py) with the c2 of mutos-plus, equal to the checked-in ones"""
    import e810bau
    c2 = e810bau.c2_datei()
    if not os.path.isfile(c2):
        pytest.skip("no c2 %s (tools/plus/basisbau.py c2 --stufen 1)" % c2)
    r = e810bau.sitzung((name,), str(tmp_path / "aus"), str(tmp_path / "arbeit"), lies(c2))[name]
    assert r[e810bau.format_(name)] == lies(os.path.join(e810bau.FERTIG, name + ".bin")), r["log"][-2000:]
