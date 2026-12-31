"""Plan 61 M1: the measurement frame tools/plus/messung.py.

  host      parser of the mailbox watch lines, markers and window, classes (swap / file system / raw), table counting,
            guest `time`, grouping of repetitions, JSON
  guest     test_gast_zaehler: a load with a known number of raw block reads (dd from the raw root device) is counted
            exactly; the sampled table high water marks agree with the guest's own pstat.
            (C1 = plus kernel only when its file exists: $K1520_PLUS_KERNEL or mutos-plus/disks/gebaut/mutos_1216.plus-p11.)
"""
import json
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import messung as M  # noqa: E402

gast = pytest.mark.gast
BASIS = 0xE838
SWAP = M.SWAP_DISKETTE


def zeilen(takt, unit, richtung, seg, cnt, blk, basis=BASIS, wer="U8001 PC=<<00>>1234 (Data, System)"):
    """watch lines of one request, in the write order of rkstart (mb_dir last)"""
    werte = [(0, 0), (1, unit), (3, 0), (4, seg >> 8), (5, seg & 255), (6, 0), (7, 0), (8, cnt >> 8), (9, cnt & 255)]
    werte += [(10 + i, b) for i, b in enumerate(blk.to_bytes(4, "big"))] + [(2, richtung)]
    return ["[wp16] c%-9d WR <<00>>%04X (em:0%04X)=%02X  %s" % (takt + i, basis + o, basis + o, v, wer) for i, (o, v) in enumerate(werte)]


def anfragen(*folge, basis=BASIS):
    p = M.Postfach(basis)
    for f in folge:
        for z in zeilen(*f, basis=basis):
            p.zeile(z)
    p.ende()
    return p.anfragen


def test_postfach_felder():
    r, = anfragen((1000, 2, 1, 3, 1024, 251))
    assert (r["unit"], r["dir"], r["seg"], r["cnt"], r["blk"]) == (2, 1, 3, 1024, 251)
    assert r["takt"] == 1000 + 13                       # the cycle of the write of mb_dir


def test_postfach_ignoriert_u880_und_fremde_adressen():
    p = M.Postfach(BASIS)
    for z in zeilen(1, 0, 0, 0, 512, 7, wer="U880 [4003] ZVE1.PC=1234"):
        p.zeile(z)
    for z in zeilen(50, 0, 0, 0, 512, 7, basis=0xD532):
        p.zeile(z)
    p.zeile("(dbg) g 1000")
    p.ende()
    assert p.anfragen == []


def test_postfach_format_schreibt_block_nach_richtung():
    p = M.Postfach(BASIS)
    z = zeilen(1, 1, 2, 0, 512, 0x10005)
    z += ["[wp16] c99 WR em:0%04X=%02X  U8001 x" % (BASIS + 10 + i, b) for i, b in enumerate((0, 0, 0, 5))]
    for x in z:
        p.zeile(x)
    p.ende()
    assert p.anfragen[0]["blk"] == 5 and p.anfragen[0]["dir"] == 2


def test_klasse():
    def k(unit, blk, seg=0, richtung=0, swap=SWAP):
        return M.klasse({"unit": unit, "blk": blk, "seg": seg, "dir": richtung}, swap)
    assert k(2, 249) == "fs" and k(2, 250, seg=1) == "swap" and k(2, 493) == "swap" and k(2, 494) == "fs"
    assert k(3, 250) == "fs" and k(3, 250, seg=2) == "raw"      # same block number on another unit is no swap
    assert k(2, 10, seg=3) == "raw" and k(1, 0, richtung=2) == "format"
    assert k(4, 13951, swap=M.SWAP_PLATTE) == "fs" and k(4, 13952, swap=M.SWAP_PLATTE) == "swap"


def test_fenster_und_zaehlen():
    a = anfragen((1, 0, 0, 0, 512, 9),                       # before the window
                 (100, 2, 0, 1, 512, 0),                     # marker
                 (200, 3, 0, 0, 512, 5), (300, 2, 1, 1, 1536, 260), (400, 2, 0, 1, 512, 260), (500, 1, 0, 2, 1024, 8),
                 (600, 2, 0, 0, 512, 0),                     # block 0 buffered: not a marker
                 (700, 2, 0, 1, 512, 0),                     # marker
                 (800, 0, 0, 0, 512, 9))
    drin, t0, t1 = M.fenster(a, 2)
    assert [r["blk"] for r in drin] == [5, 260, 260, 8, 0] and (t0, t1) == (113, 713)
    z = M.zaehlen(drin, SWAP)
    assert z["klassen"]["fs"] == {"lesen": [2, 2], "schreiben": [0, 0]}
    assert z["klassen"]["swap"] == {"lesen": [1, 1], "schreiben": [1, 3]}
    assert z["klassen"]["raw"] == {"lesen": [1, 2], "schreiben": [0, 0]}
    assert z["einheiten"]["2"] == {"lesen": [2, 2], "schreiben": [1, 3]}
    assert M.fenster(a[:3], 2)[2] is None and M.fenster([], 2) == ([], None, None)


def test_tabellen_zaehlen():
    proc = bytearray(28 * 30)
    proc[0] = 1
    proc[28 * 5] = 3
    proc[28 * 6 + 1] = 1                                     # p_flag only: free entry
    assert M.belegt(bytes(proc), "proc") == 2
    f = bytearray(8 * 50)
    f[1] = 2
    f[8 * 49 + 1] = 1
    assert M.belegt(bytes(f), "file") == 2
    ino = bytearray(74 * 50)
    ino[74 * 3 + 1] = 1
    assert M.belegt(bytes(ino), "inode") == 1


def test_dump_und_time():
    z = ["(dbg)   em:0023C       88 8E 00 01 02 03 04 05  06 07 08 09 0A 0B 0C 0D   |......|", "noise"]
    assert M.dump_bytes(z) == bytes([0x88, 0x8E] + list(range(14)))
    t = M.zeit_parsen("\nreal      1:05.3\nuser        10.0\nsys       :00.0\n")
    assert t == {"real": 65.3, "user": 12.0, "sys": 0.0}      # user/sys: 60 Hz -> 50 Hz


def _satz(wdh, sek, fs):
    k = {n: {"lesen": [0, 0], "schreiben": [0, 0]} for n in ("fs", "swap", "raw")}
    k["fs"]["lesen"] = [fs, fs]
    return {"konfig": "C1", "em": "em256", "profil": "L2", "n": 0, "wdh": wdh, "maschine_s": sek, "ok": True, "ende": "ok",
            "anfragen": {"klassen": k, "einheiten": {}}, "tabellen": {"proc": 5 + wdh, "inode": 9, "file": 4}, "meldungen": [],
            "time": {}}


def test_zusammen_und_json(tmp_path, capsys):
    g, = M.zusammen([_satz(0, 10.0, 100), _satz(1, 10.5, 104)])
    assert g["mittel"]["maschine_s"] == 10.25 and g["streuung"]["maschine_s"] == 0.5
    assert g["mittel"]["fs_l"] == 102 and g["streuung"]["fs_l"] == 4 and g["tabellen"]["proc"] == 6 and g["ok"]
    a, b = tmp_path / "a.json", tmp_path / "alle.json"
    a.write_text(json.dumps([_satz(0, 10.0, 100), _satz(1, 10.5, 104)]))
    assert M.main(["bericht", str(a), "--json", str(b)]) == 0
    assert "10.25(0.5)" in capsys.readouterr().out
    x = json.loads(b.read_text())
    assert x["zusammen"][0]["laeufe"] == 2 and len(x["laeufe"]) == 2
    assert M.main(["bericht", str(b)]) == 0                 # the merged file is input again


def test_profile_und_skripte():
    for name in ("L0", "L2", "L4", "L5"):
        p = M.profil(name)
        s = M.skripte(p)
        _, schritte, marken = M.schritte_profil(p, "diskette")
        last = [x for x in schritte if x[0] == "sh" and "last.sh" in x[1]]
        if name == "L4":                                 # typed directly: no time, no script shell
            assert p["direkt"] and not last
            last = [x for x in schritte if x[0] == "sh" and "|cat|" in x[1]]
        assert len(last) == 1 and last[0][1].count("dd if=/dev/rrk2 of=/dev/null count=1") == M.FENSTER
        assert [x[0] for x in schritte] == ["sh", "versatz", "sh", "sh"] and sorted(marken) == ["m1", "m2", "m3"]
        assert all(ord(c) < 128 for c in "".join(s.values()))
        assert all(len(x[1]) <= M.ZEILE for x in schritte if x[0] == "sh"), "typed line below the tty line limit"
    assert "rrk4" in M.marke_befehl("platte")
    p = M.profil("L3", 4)
    assert len([v for v in p["vor"] if v.startswith("cp ")]) == 4 and re.match(p["erwartet"], "s1.o\ns2.o\ns3.o\ns4.o\n")
    with pytest.raises(M.Fehler):
        M.profil("L9")


def test_direkte_profile_passen_in_eine_zeile():
    for name, ns in (("L3", M.L3_N), ("L6", M.L6_N)):
        for n in ns:
            M.schritte_profil(M.profil(name, n), "diskette")       # raises when the typed line is too long


def test_meldungen():
    assert M.fremde_zeilen("sh: cannot fork\n\nreal      1.0\nuser   0.0\nsys  0.0\n") == ["sh: cannot fork"]
    assert M.PANIK.search("ap space") and M.PANIK.search("t of swap") and M.PANIK.search("panic: iinit") and not M.PANIK.search("@@M1")


def test_postfachadresse_je_kernel():
    """the original kernel has the mailbox at D532; the current plus layout is taken from seg0karte"""
    assert M.seg0karte.postfach(bytes(0x1000))[0] == 0xD532
    assert M.seg0karte.postfach()[0] == M.seg0karte.adresse("_rkmbox")


# ------------------------------------------------------------------------------------------------------------------ guest

N_ROH = 37


def _gegenprobe():
    p = M.profil("L0")
    # N_ROH raw reads of one block each: known from the command, not from the tool
    # unit 1 (the /usr disk): not the root unit, so no marker and no swap.  No `skip`: the V7 dd skips by reading.
    p["last"] = ["dd if=/dev/rrk1 of=/dev/null bs=512 count=%d 2>dd.err" % N_ROH, "/mnt/pstat -p >pp",
                 "/mnt/pstat -i >pi", "/mnt/pstat -f >pf"]
    p["nach"] = ["cat dd.err pp pi pf >res"]
    p["dateien"] = dict(M._cmd_programme(_gegenprobe.arbeit, ("pstat",)))
    return p


@gast
@pytest.mark.parametrize("konfig", ["C0", "C1"])
def test_gast_zaehler(tmp_path, monkeypatch, konfig):
    import cpa
    import emu
    if emu.fehlt() or cpa.fehlt(werkzeug=True):
        pytest.skip("emulator or CP/M tool chain missing")
    kernel = None
    if konfig == "C1":
        kernel = os.environ.get("K1520_PLUS_KERNEL") or M.PLUS_KERNEL
        if not os.path.isfile(kernel):
            pytest.skip("no plus kernel file")
    _gegenprobe.arbeit = str(tmp_path)
    monkeypatch.setattr(M, "AUSFUEHRBAR", M.AUSFUEHRBAR + ("pstat",))
    s = M.messen(str(tmp_path / "lauf"), konfig, "L0", kernel=kernel, p=_gegenprobe())
    assert s["ok"], s
    assert s["anfragen"]["klassen"]["raw"] == {"lesen": [N_ROH, N_ROH], "schreiben": [0, 0]}, s["anfragen"]
    assert s["anfragen"]["klassen"]["fs"]["lesen"][0] > 0 and s["maschine_s"] > 0 and s["time"]["real"] > 0
    assert s["maschine_s"] >= s["time"]["real"] - 2, s     # the window contains the load (time counts whole seconds)
    res = s["res"]
    assert "%d+0 records in" % N_ROH in res, res[:200]
    assert s["anfragen"]["einheiten"]["1"]["lesen"][0] >= N_ROH
    for name, muster in (("proc", r"(\d+) processes"), ("inode", r"(\d+) active inodes"), ("file", r"(\d+) open files")):
        wert = int(re.search(muster, res).group(1))
        assert wert <= s["tabellen"][name] <= wert + 6, (name, wert, s["tabellen"])
