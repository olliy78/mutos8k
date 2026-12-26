"""Plan 68 M5: ex/vi 3.7 (2.11BSD) with termlib as an E831 program on the EM1024.

  host   sources: licence and origin files, every file changed against 2.11BSD says so, termcap entry of the console
  guest  (skipped without $K1520_E831_KERNEL, see tests/ovhilfe.py) ex edits a file in line mode; vi: the screen after
         a change, an inserted line and an appended one, then the saved file

Status: the guest part has never run -- there is no kernel with E831 yet.  The expected screens were taken from the same
binary logic run on the host; adjust them only if the difference is explained.
"""
import pytest

import ovhilfe

T = ovhilfe.QUELLEN
TEXT = b"alpha\nbravo\ncharlie\ndelta\n"
NACH_EX = b"alpha\nBRAVO\ncharlie\ndelta\n"


def test_herkunft_und_lizenz():
    for d in ("ex", "termlib"):
        assert "RetroBSD/2.11BSD" in (T / d / "HERKUNFT").read_text()
    assert "Regents of the University of California" in (T / "ex" / "COPYRIGHT").read_text()
    assert "mutos-plus (plan 68 M5), changed against 2.11BSD" in (T / "ex" / "ex_io.c").read_text(encoding="latin-1")
    termcap = (T / "termlib" / "termcap").read_text()
    assert r"co|console|a5120" in termcap and r":cm=\E%.%.:" in termcap


@pytest.mark.gast
def test_ex_und_vi(tmp_path):
    kernel = ovhilfe.kern()
    ex = ovhilfe.programm("ex", str(tmp_path))
    dateien = {"etc/termcap": (T / "termlib" / "termcap").read_bytes(), "tmp/ex": ex, "tmp/f.txt": TEXT}
    schritte = [
        ("ex f.txt\\r", ":"),
        ("2s/bravo/BRAVO/\\rw f.out\\rq\\r", "f.out"),
        ("ln ex vi;clear;vi f.txt\\r", "charlie"),
        ("jcwBRAVO\\eox y z\\eggG$iz\\e", "deltz"),
        (":wq\\r", "characters"),
    ]
    # "ln ex vi": vi is ex under another name.  "iz" at "$" inserts before the last character.
    schirme, erg = ovhilfe.bedienen(str(tmp_path / "lauf"), kernel, dateien, ("tmp/ex",), schritte, ["f.out", "f.txt"])
    assert erg["f.out"] == NACH_EX
    bild = schirme[3]
    assert bild[:5] == ["alpha", "BRAVO", "x y z", "charlie", "deltza"], bild
    assert all(z == "~" for z in bild[5:23]), bild
    assert erg["f.txt"] == b"alpha\nBRAVO\nx y z\ncharlie\ndeltza\n"


def test_korrekturen_notiert():
    for n in ("ex_re.c", "ex_subr.c", "ex_voper.c", "ex_vops.c"):
        assert "plan 68 M5" in (T / "ex" / n).read_text(encoding="latin-1"), n
    assert "Out of memory@- too many lines to save for undo" in (T / "ex" / "ex_vops.c").read_text(encoding="latin-1")


@pytest.mark.gast
def test_ex_korrekturen(tmp_path):
    """Faults found with the unsigned char of MUTOS cc (\\1 in :s), a c1 fault (cnt *= f() in d3w) and the unchecked
    morelines() of a macro with a full data segment (endless loop before)."""
    kernel = ovhilfe.kern()
    ex = ovhilfe.programm("ex", str(tmp_path))
    gross = b"".join(b"line %05d\n" % i for i in range(1, 8001))
    dateien = {"etc/termcap": (T / "termlib" / "termcap").read_bytes(), "tmp/ex": ex, "tmp/f.txt": TEXT,
               "tmp/g.txt": b"one two three four five\n", "tmp/big": gross}
    schritte = [
        ("ex f.txt\\r", ":"),
        ("2s/\\\\(br\\\\)avo/\\\\1AVO/\\rw f.out\\rq\\r", "f.out"),
        ("ln ex vi;clear;vi g.txt\\r", "five"),
        ("d3w:wq\\r", "characters"),
        ("clear;vi big\\r", "8000 lines"),
        (":map q ddp\\rq", "Out of memory"),
        (":q!\\r", "#"),
    ]
    _, erg = ovhilfe.bedienen(str(tmp_path / "lauf"), kernel, dateien, ("tmp/ex",), schritte, ["f.out", "g.txt"])
    assert erg["f.out"] == b"alpha\nbrAVO\ncharlie\ndelta\n"
    assert erg["g.txt"] == b"four five\n"
