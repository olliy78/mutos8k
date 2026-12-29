"""Plan 67 H4: program builds on the GIDE hard disk (uspace.hd_bauen, pipeline.py --hd, erg.py --hd).

  host     the switches, the guest commands (same as on floppies), the files of a session, the assignment of the results
  gast     two programs in one session, one with a syntax error (counter-test); long, only with K1520_PLUS=1: hard disk == floppy
"""
import os
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import erg as E        # noqa: E402
import pipeline as P   # noqa: E402
import uspace as U     # noqa: E402

gast = pytest.mark.gast


@pytest.fixture
def plus(monkeypatch):
    monkeypatch.setenv("MUTOS_SYSTEM", "plus")
    for var in ("MUTOS_USR_DISK", "MUTOS_CMD_DISK", "MUTOS_ROOT_DISK", "MUTOS_BOOT_DISK", "USERSPACE_KEEPS", "USERSPACE_STUFEN"):
        monkeypatch.delenv(var, raising=False)


# ------------------------------------------------------------------------------------------------------------------ host

def test_befehle_diskette(plus):
    s, _ = U.bau_plan("neu", "int x;", {"libc_alt0.a": b"L"}, libs=["libc_alt0.a"])
    assert s[0][2] == ["cd /tmp;cc -O -s -I/mnt -o neu /mnt/neu.c /mnt/libc_alt0.a >neu.err 2>&1;cd /mnt"]
    assert s[0][3] == ["neu", "neu.err"]


def test_befehle_platte_gleich_bis_auf_die_ordner(plus):
    xcc = {"xcc": "x", "c2x": "y", "flags": "ab"}
    for text in ("int x;", U.Module({"a.c": "a", "b.c": "b"})):
        alt, _ = U.bau_plan("neu", text, libs=["l.a"], xcc=xcc)
        neu, _ = U.bau_plan("neu", text, libs=["l.a"], xcc=xcc, mnt="/h/p3", tmp="/tmp/p3", platte=True)
        assert [c.replace("/h/p3", "/mnt").replace("/tmp/p3", "/tmp") for c in neu[0][2]] == alt[0][2]


def test_platte_keine_stufen(plus):
    gross = "x" * (U.STUFEN_AB + 1)
    assert any("/usr/lib/c0" in c for c in U.bau_plan("neu", gross)[0][0][2])
    assert U.bau_plan("neu", gross, platte=True)[0][0][2] == U.bau_plan("neu", "x", platte=True)[0][0][2]


def test_hd_dateien(plus, tmp_path, monkeypatch):
    """two jobs of the same variant name do not collide; xcc, c2x and the reduced libc.a are in place for their job only"""
    monkeypatch.setattr(U, "platte_holen", lambda *a: b"ALL")
    monkeypatch.setattr(U, "libc_klein", lambda d: b"ONE")
    (tmp_path / "xcc").write_bytes(b"XCC")
    (tmp_path / "c2x").write_bytes(b"C2X")
    jobs = [dict(name="neu", text="eins", kopf={"h.h": b"H"}),
            dict(name="neu", text="zwei", xcc={"xcc": str(tmp_path / "xcc"), "c2x": str(tmp_path / "c2x"), "flags": "a"})]
    dateien, aus, befehle, rueck, _ = U.hd_dateien(jobs, str(tmp_path))
    assert (dateien["h/p0/neu.c"], dateien["h/p1/neu.c"], dateien["h/p0/h.h"]) == ("eins", "zwei", b"H")
    assert dateien["tmp/p0/.d"] == dateien["tmp/p1/.d"] == ""
    assert rueck == ["p0/neu", "p0/neu.err", "p1/neu", "p1/neu.err"]
    assert aus == ["usr/bin/xcc", "usr/lib/c2x"] and dateien["usr/bin/xcc"] == b"XCC"
    assert dateien["h/libc.one"] == b"ONE" and dateien["h/libc.all"] == b"ALL"
    i = befehle.index("echo build 1 neu")
    assert befehle[i + 1:i + 4] == ["cp /h/x1/xcc /usr/bin/xcc", "cp /h/x1/c2x /usr/lib/c2x", "cp /h/libc.one /usr/lib/libc.a"]
    assert befehle[-1] == "cp /h/libc.all /usr/lib/libc.a" and not any("libc." in b for b in befehle[:i])


def test_hd_bauen_zuordnung(plus, tmp_path, monkeypatch):
    """one job fails to compile: its messages arrive, the other one keeps its binary; the image is removed"""
    import hdrun
    monkeypatch.setenv("MUTOS_GASTBAU", "1")     # plan 72 H3: this is the guest way (hdrun.lauf)
    bild = tmp_path / "platte.img.gz"

    def lauf(arbeit, dateien, befehle, rueck, **kw):
        assert kw["programme"] is False
        bild.write_bytes(b"")
        kw["ausgabe"].update(dauer=7.0, prep=1.0, takte=hdrun.HZ, log="l", bild=str(bild))
        return dict.fromkeys(rueck, None) | {"p0/a": b"BIN", "p0/a.err": b"", "p1/b.err": b"syntax error"}

    monkeypatch.setattr(hdrun, "lauf", lauf)
    a, b = U.hd_bauen(str(tmp_path), [dict(name="a", text="a"), dict(name="b", text="b")], log=lambda *x: None)
    assert a == {"bin": b"BIN", "err": "", "s": None, "dauer": 7.0}
    assert b == {"bin": None, "err": "syntax error", "s": None, "dauer": 7.0}
    assert not bild.exists()


def test_nur_plus(monkeypatch):
    monkeypatch.setenv("MUTOS_SYSTEM", "mutos8000")
    with pytest.raises(SystemExit, match="MUTOS-plus only"):
        U.gast_bauen("x", {"a": "a"}, hd=True)
    for main, args in ((P.main, ["bau", "date", "--hd"]), (E.main, ["bau", "yes", "--hd"])):
        with pytest.raises(SystemExit, match="MUTOS-plus only"):
            main(args)


def test_ersetzte_werkzeugplatte(plus, monkeypatch):
    monkeypatch.setenv("MUTOS_USR_DISK", "/x.hfe")
    with pytest.raises(SystemExit, match="MUTOS_USR_DISK"):
        U.hd_pruefen()


@pytest.mark.parametrize("main, args, text", [
    (P.main, ["vergleich", "date", "--hd"], "bau and alles only"),
    (P.main, ["bau", "date,mkfs"], "needs --hd"),
    (E.main, ["test", "yes", "--hd"], "bau and alles only"),
])
def test_schalter(main, args, text, capsys):
    with pytest.raises(SystemExit) as e:
        main(args)
    assert e.value.code == 2 and text in capsys.readouterr().err


@pytest.mark.parametrize("schalter, hd", [([], False), (["--hd"], True)])
def test_vorgabe_diskette(plus, monkeypatch, tmp_path, schalter, hd):
    wege = []
    monkeypatch.setattr(P, "bau_vorbereiten", lambda n, a: (str(tmp_path), {}, {}, [], None))
    monkeypatch.setattr(P.U, "gast_bauen", lambda *a, **k: wege.append(k["hd"]) or {})
    assert P.main(["bau", "date"] + schalter) == 0 and wege == [hd]


def test_pipeline_liste(plus, monkeypatch, tmp_path):
    """NAME,NAME with --hd: one session, every program gets its own results back"""
    monkeypatch.setattr(U, "pruefe", lambda: None)
    monkeypatch.setattr(P, "bau_vorbereiten", lambda n, a: (str(tmp_path / n), {"neu": n}, {}, [], None))
    rufe = []

    def hd_bauen(arbeit, auftraege):
        rufe.append(len(auftraege))
        return [{"bin": j["text"].encode(), "err": "", "s": None, "dauer": 1.0} for j in auftraege]

    monkeypatch.setattr(U, "hd_bauen", hd_bauen)
    assert P.main(["bau", "date,mkfs", "--hd"]) == 0 and rufe == [2]
    for n in ("date", "mkfs"):
        assert (tmp_path / n / "bau" / "neu.bin").read_bytes() == n.encode()


# ----------------------------------------------------------------------------------------------------------------- guest

def _bauen(*args, **kw):
    try:
        return U.gast_bauen(*args, **kw)
    except U.Fehlt as e:
        pytest.skip(str(e))


@gast
def test_syntaxfehler_neben_gutem(plus, tmp_path, monkeypatch):
    """counter-test: the broken program has no binary but the compiler's messages; the good one equals its floppy build"""
    monkeypatch.setenv("MUTOS_GASTBAU", "1")     # plan 72 H3: the hard disk way in the guest (host: test_plus_h3_hostbau.py)
    try:
        wz = E.werkzeug_hash()
    except U.Fehlt as e:
        pytest.skip(str(e))
    # sleep: its checked-in build is linked with the delivered libc.a, as every program of the hard disk image (plan 71 A3)
    assert E.fertig_stand("sleep", wz) == "aktuell", "reference build of sleep is stale"
    q, koepfe = E.quellen("sleep")
    erg = _bauen(str(tmp_path), {"kaputt": "main() { int; }}\n", "sleep": q}, koepfe, hd=True)
    assert erg["kaputt"]["bin"] is None and "kaputt.c" in erg["kaputt"]["err"], erg["kaputt"]
    with open(E.pfad("sleep", "fertig", "sleep.bin"), "rb") as f:
        assert erg["sleep"]["bin"] == f.read()


@gast
def test_platte_gleich_diskette(plus, tmp_path, monkeypatch):
    if not os.environ.get("K1520_PLUS"):
        pytest.skip("long: set K1520_PLUS=1")
    monkeypatch.setenv("MUTOS_GASTBAU", "1")     # plan 72 H3: both ways in the guest
    # the hard disk image has the delivered libc.a and c1: the floppy build gets the same (erg._plus_usr), else it links the
    # shipped libc.a and cannot be equal
    import gast_as
    monkeypatch.setattr(gast_as, "disk", gast_as.disk)
    monkeypatch.setattr(E, "_PLUS_USR", [])
    try:
        E._plus_usr(str(tmp_path / "usr"))
    except U.Fehlt as e:
        pytest.skip(str(e))
    for name, extra in (("hd", ["--hd"]), ("disk", [])):
        for prog in ("date", "ncheck"):
            if P.main(["bau", prog, "--arbeit", str(tmp_path / name / prog)] + extra) == U.SKIP:
                pytest.skip("emulator or disk missing")
    for prog in ("date", "ncheck"):
        a, b = (tmp_path / w / prog / "bau" / "neu.bin" for w in ("hd", "disk"))
        assert a.read_bytes() == b.read_bytes(), prog
