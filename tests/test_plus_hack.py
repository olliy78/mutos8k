"""Plan 68 M5: hack 1.0.3 (2.11BSD) as an E831 program on the EM1024.

  host   sources: licence and origin files, the port notes, the overlay plan names every module once
  guest  (skipped without $K1520_E831_KERNEL, see tests/ovhilfe.py) new game: character choice, map with the hero and the
         status line in the last screen line, inventory, save, restore, quit

The messages are moved into hackdir/strings at build time (tools/userspace/xstr.py): data+BSS about 37 KB.
"""
import json
import re

import pytest

import ovhilfe

T = ovhilfe.QUELLEN / "hack"


def test_herkunft_lizenz_und_overlayplan():
    assert "RetroBSD/2.11BSD" in (T / "HERKUNFT").read_text()
    c = (T / "COPYRIGHT").read_text()
    assert "Jay Fenlason" in c and "Stichting Centrum voor Wiskunde en Informatica" in c
    k = json.loads((T / "ovbau.json").read_text())
    module = k["root"] + [m for o in k["overlays"] for m in o]
    assert sorted(module) == sorted(p.stem for p in T.glob("*.c")) and len(k["overlays"]) == 5
    assert "typedef\tshort\tschar;" in (T / "config.h").read_text(encoding="latin-1")   # char is unsigned


def test_meldungen_in_datei():
    """xstr: every literal first argument of the named functions is gone, its text is found at the offset."""
    import ovbau
    k = json.loads((T / "ovbau.json").read_text())
    quellen, blob = ovbau.quellen("hack", k)
    orte = [int(x) for t in quellen.values() for x in re.findall(rb"\bxs\((\d+)\)", t)]
    assert len(orte) > 500 and len(blob) > 15000
    assert all(o == 0 or blob[o - 1:o] == b"\0" for o in orte)
    assert b"welcome to " in blob and b"welcome to " not in quellen["hack.main.c"]
    n = int(re.match(rb"#define XSLEN (\d+)", quellen["xs.c"]).group(1))
    assert n == max(len(x) + 1 for x in blob.split(b"\0"))


def test_xstr_nur_ganze_argumente():
    import xstr
    neu, blob, n = xstr.transform({"a.c": 'f(){ pline("x\\t%s", a); pline(q ? "a" : "b"); pline("ab"); g("no"); }\n'
                                          '#define M pline("m")\n'}, ["pline"])
    assert blob == b"x\t%s\0ab\0" and n == 5
    assert neu["a.c"] == ('char *xs();\nf(){ pline(xs(0), a); pline(q ? "a" : "b"); pline(xs(5)); g("no"); }\n'
                          '#define M pline("m")\n')


@pytest.mark.gast
def test_neues_spiel(tmp_path):
    kernel = ovhilfe.kern()
    hack = ovhilfe.programm("hack", str(tmp_path))
    d = "usr/games/lib/hackdir/"
    dateien = {"etc/termcap": (ovhilfe.QUELLEN / "termlib" / "termcap").read_bytes(), "tmp/hack": hack,
               d + "perm": b"", d + "record": b"", d + "save/.d": b""}
    for f in ("data", "help", "hh", "rumors"):
        dateien[d + f] = (T / f).read_bytes()
    import ovbau
    dateien[d + "strings"] = ovbau.quellen("hack", json.loads((T / "ovbau.json").read_text()))[1]
    schritte = [
        ("hack\\r", "experienced"),
        ("y", "what kind of character"),
        ("t", "welcome to hack"),
        (" i", "food ration"),
        ("    S", "Be seeing you"),
        ("hack\\r", "Level 1"),
        (" Qy", "points"),
    ]
    schirme, _ = ovhilfe.bedienen(str(tmp_path / "lauf"), kernel, dateien, ("tmp/hack",), schritte, [])
    karte = schirme[2]
    assert any("---" in z for z in karte[1:22]) and any("|" in z for z in karte[1:22]), karte     # "@" is under the cursor
    assert "Level 1" in karte[23] and "Hp  10(10)" in karte[23], karte     # 22 when the tty driver folds lines
    nach = schirme[5]
    assert "Level 1" in nach[23] and any(z.strip() for z in nach[1:22]), nach


def test_c1_faktor_ueber_variable():
    """MUTOS c1 takes a function result as factor or dividend from the wrong register: rand() % n and rnd() * n of
    hack go through a variable."""
    d = ovhilfe.QUELLEN / "hack"
    assert "r = rand();\n\treturn(r % (hi - lo + 1) + lo);" in (d / "hack.mklev.c").read_text(encoding="latin-1")
    for n in ("hack.fight.c", "hack.worm.c", "hack.mkobj.c", "hack.mkshop.c", "hack.u_init.c"):
        assert "c1 fault" in (d / n).read_text(encoding="latin-1"), n


def test_cursor_und_breite():
    """tgoto() of termlib needs the UP and BC of hack (rows 0, 4, 10); the tty driver must not fold lines."""
    d = ovhilfe.QUELLEN / "hack"
    assert "extern char *UP, *BC;" in (d / "hack.termcap.c").read_text(encoding="latin-1")
    for f in (d / "hack.ioctl.c", ovhilfe.QUELLEN / "ex" / "ex_mutos.c"):
        assert "pgbuf[PGLEN] = pgbuf[PGWIDTH] = 0;" in f.read_text(encoding="latin-1"), f
