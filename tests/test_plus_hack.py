"""Plan 68 M5: hack 1.0.3 (2.11BSD) as an E831 program on the EM1024.

  host   sources: licence and origin files, the port notes, the overlay plan names every module once
  guest  (skipped without $K1520_E831_KERNEL, see tests/ovhilfe.py) new game: character choice, map with the hero and the
         status line, inventory, quit

Status: the guest part has never run -- there is no kernel with E831 yet.  Data+BSS are about 58 KB, so only about 7 KB
remain for heap and stack: a long game may end with "Cannot get N bytes".
"""
import json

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


@pytest.mark.gast
def test_neues_spiel(tmp_path):
    kernel = ovhilfe.kern()
    hack = ovhilfe.programm("hack", str(tmp_path))
    d = "usr/games/lib/hackdir/"
    dateien = {"etc/termcap": (ovhilfe.QUELLEN / "termlib" / "termcap").read_bytes(), "tmp/hack": hack,
               d + "perm": b"", d + "record": b"", d + "save/.d": b""}
    for f in ("data", "help", "hh", "rumors"):
        dateien[d + f] = (T / f).read_bytes()
    schritte = [
        ("hack\\r", "experienced"),
        ("y", "what kind of character"),
        ("t", "welcome to hack"),
        (" i", "food ration"),
        ("    Qy", "points"),
    ]
    schirme, _ = ovhilfe.bedienen(str(tmp_path / "lauf"), kernel, dateien, ("tmp/hack",), schritte, [])
    karte = schirme[2]
    assert any("@" in z for z in karte[1:22]), karte
    assert "Level 1" in karte[22] and "Hp  10(10)" in karte[22], karte
