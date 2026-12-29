"""EMTEST, the CP/A diagnostic of the EM1024/MMU board (em1024mmu/emtest).

Host: the checked-in emtest.com matches the sources; the tables of the step programs are consistent.
Guest (`gast`): every variant passes on a healthy (emulated) card, and every block of checks turns red with a built-in
fault (debugger command `emstoer`), with the wrong variant or with the wrong GAL.  The step mode is compared cycle by
cycle with the bus cycle the emulator says the U8001 stands in -- an independent check of the tables EMTEST shows.

The guest tests need an a5120emu with `emdiag`, `emstoer` and the diagnostic bits of B0H (K1520EMU); the 4 MB
tests need `--em em1024+mapper+4m`.  The emulator cannot break MA20/MA21 on the U880 side or cross them, so those
faults are built into a copy of emtest.com (B0H bit table MBBITS; the mapper entry of the U8001 program).
"""
import importlib.util
import os
import re
import sys

import pytest

import emu
import pfade

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMTEST = os.path.join(ROOT, "em1024mmu", "emtest")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
sys.path.insert(0, os.path.join(ROOT, "tools", "em1024"))
import cpa  # noqa: E402
import emtest_lauf  # noqa: E402

gast = pytest.mark.gast


def _bau():
    spec = importlib.util.spec_from_file_location("emtest_build", os.path.join(EMTEST, "build.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_com_passt_zur_quelle():
    if emu.fehlt() or not emu.cpm_bau().werkzeugkette_da():
        pytest.skip("CP/M tool chain missing")
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(EMTEST, "build.py"), "--check"], capture_output=True, text=True,
                       timeout=900)
    if r.returncode == 77:
        pytest.skip("tool chain missing")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


def test_programm_bleibt_unter_dem_fenster():
    """Program and stack must stay below the card window at 7000H."""
    assert os.path.getsize(os.path.join(EMTEST, "emtest.com")) <= 0x7000 - 0x0100


def test_schritttabellen():
    b = _bau()
    assert sorted(b.SPEC) == [1, 2, 3, 4, 5, 6]
    zeilen = b.pins()
    assert any("AD0=1 " in z for z in zeilen)
    assert sum(z.count("=U40") for z in zeilen) == 16


# -------------------- guest ----------------------------------------------------
def _gast():
    if cpa.fehlt(werkzeug=False):
        pytest.skip("emulator missing")
    probe = emu.binary("k1520dbg")
    with open(probe, "rb") as f:
        if b"emstoer" not in f.read():
            pytest.skip("this emulator has no diagnosis support of the EM1024 (emstoer/emdiag)")


def _lauf(tmp_path, args, **kw):
    _gast()
    _, letzter, log = emtest_lauf.lauf(str(tmp_path), args.split(), **kw)
    return letzter, log


GESUND = [
    ("Z8001 A /N", {}),
    ("EM256 A /N", {"em": "em256"}),
    ("RAM A /N", {"em": "em1024"}),
    ("GIDE A /N /S", {"em": "em1024", "gide": True}),
    ("VOLL A /N /S", {"gide": True}),
]


@gast
@pytest.mark.parametrize("args,kw", GESUND, ids=[a.split()[0] for a, _ in GESUND])
def test_heile_karte_besteht(tmp_path, args, kw):
    s, _ = _lauf(tmp_path, args, **kw)
    assert "ALLE Stufen bestanden, Variante %s" % args.split()[0] in s, s
    assert "FEHLER" not in s, s


def _mit_option(monkeypatch, *option):
    """Further options for the debugger, e.g. "--em-mhz", "8"."""
    run = cpa.subprocess.run

    def mit_option(args, *a, **k):
        if os.path.basename(args[0]) == "k1520dbg":
            args = [args[0], *option] + list(args[1:])
        return run(args, *a, **k)
    monkeypatch.setattr(cpa.subprocess, "run", mit_option)


def _mit_zufall(monkeypatch, saat):
    _mit_option(monkeypatch, "--em-zufall", str(saat))


@pytest.fixture(autouse=True)
def _takt(monkeypatch):
    """EMTEST_MHZ=8 runs the guest tests of this file with a faster U8001 (em1024mmu/doc/takt8.md)."""
    if os.environ.get("EMTEST_MHZ"):
        _mit_option(monkeypatch, "--em-mhz", os.environ["EMTEST_MHZ"])


@gast
@pytest.mark.parametrize("mhz", ["7", "8"])
def test_heile_karte_mit_schnellerem_u8001(tmp_path, monkeypatch, mhz):
    _gast()
    monkeypatch.delenv("EMTEST_MHZ", raising=False)
    _mit_option(monkeypatch, "--em-mhz", mhz)
    s, _ = _lauf(tmp_path, "VOLL A /N /S", gide=True)
    assert "ALLE Stufen bestanden, Variante VOLL" in s and "FEHLER" not in s, s


@gast
def test_heile_karte_mit_zufaelligem_einschaltzustand(tmp_path, monkeypatch):
    """Attribute memory, DRAM and mapper tables random after power on."""
    _gast()
    _mit_zufall(monkeypatch, 4711)
    s, _ = _lauf(tmp_path, "Z8001 A /N /S")
    assert "ALLE Stufen bestanden" in s, s


@gast
@pytest.mark.parametrize("stufe", range(1, 11))
def test_einzelne_stufe_nach_dem_einschalten(tmp_path, monkeypatch, stufe):
    """Every stage alone, first thing after power on with random contents: no stage may rely on an earlier one."""
    _gast()
    _mit_zufall(monkeypatch, 100 + stufe)
    s, _ = _lauf(tmp_path, "VOLL %d /N /S" % stufe, takte=1_500_000_000, gide=stufe == 5)
    assert "Stufe bestanden" in s and "EMTEST beendet" in s, s
    assert "FEHLER" not in s, s


# (id, EMTEST arguments, built-in faults, options, text that must appear)
ROT = [
    ("b0h", "Z8001 1 /N", ["b0h 0x10"], {}, "Datentreiber A11, RN706"),
    ("b0h_register", "Z8001 1 /N", ["b0h 0x01"], {}, "Datentreiber A11"),
    ("pio_a", "Z8001 2 /N", ["pioa1 0x10"], {}, "PIO A"),
    ("attribut", "Z8001 3 /N", ["att 1"], {}, "Attribut-RAM"),
    ("datenbit_ungerade", "Z8001 4 /N /S", ["dbit 3"], {}, "U304/U305"),
    ("datenbit_gerade", "Z8001 4 /N /S", ["dbit 11"], {}, "U302/U303"),
    ("adressleitung", "Z8001 4 /N /S", ["abit 5"], {}, "Adressleitung A5"),
    ("segmentleitung", "Z8001 4 /N /S", ["sg 2"], {}, "Leitung SG2"),
    ("keine_gide", "GIDE 5 /N", [], {"em": "em1024"}, "keine RTC"),
    ("a35", "Z8001 7 /N", ["a35 0x04"], {}, "A35, Port AEH"),
    ("status8", "Z8001 7 /N", ["st8 0x01"], {}, "A36"),
    ("a33_int16", "Z8001 8 /N /S", ["a33 0x10"], {}, "A33 Bit 4"),
    ("schrittzaehler", "Z8001 8 /N /S", ["a33 0x08"], {}, "A53/A54"),
    ("segmentweiche", "Z8001 8 /N /S", ["sg 1"], {}, "Verdacht"),
    ("mapper_ram", "Z8001 9 /N", ["map 2"], {}, "U505/U506"),
    ("schutz_ram", "Z8001 9 /N", ["prot 1"], {}, "U505/U506"),
    ("mapperregister_reset", "Z8001 9 /N", ["mreg"], {}, "74HCT273"),
    ("segsel_ohne_system", "Z8001 9 /N", ["mapsys 0"], {}, "Teilschritt 0003"),
    ("segsel_plan61", "Z8001 9 /N", ["mapsys 1"], {}, "Teilschritt 0003"),
    ("segsel_nur_befehle", "Z8001 9 /N", ["mapsys 2"], {}, "Teilschritt 0003"),
    ("segsel_nur_segment_0", "Z8001 9 /N", ["mapsys 3"], {}, "Teilschritt 0005"),
    ("system_schutz", "Z8001 10 /N", ["mapsys 0"], {}, "Teilschritt 0010"),
    ("kein_segt", "Z8001 10 /N", ["segtoff"], {}, "SEGT-Flipflop"),
    ("fehlerwort", "Z8001 10 /N", ["flt 0x0100"], {}, "U510/U511"),
    ("ohne_mapper", "Z8001 9 /N", [], {"em": "em1024"}, "U505/U506"),
    ("falsche_variante", "VOLL A /N /S", [], {"em": "em256"}, "ABBRUCH: Fehler in Stufe 1"),
]


@gast
@pytest.mark.parametrize("args,fehler,kw,text", [r[1:] for r in ROT], ids=[r[0] for r in ROT])
def test_eingebauter_fehler_schlaegt_an(tmp_path, args, fehler, kw, text):
    s, _ = _lauf(tmp_path, args, vor=["emstoer " + f for f in fehler], **kw)
    assert "FEHLER" in s, s
    assert text in s, s
    assert "ALLE Stufen bestanden" not in s and "Stufe bestanden" not in s, s


@gast
def test_diagnose_gal_wird_erkannt(tmp_path):
    s, _ = _lauf(tmp_path / "a", "Z8001 1 /N", vor=["emdiag on"])
    assert "mode_diag.jed (Einzelschritt)" in s, s
    s, _ = _lauf(tmp_path / "b", "Z8001 7 /N", vor=["emdiag on"])
    assert "Stufe bestanden" in s, s
    s, _ = _lauf(tmp_path / "c", "Z8001 8 /N", vor=["emdiag on"])
    assert "braucht mode.jed" in s, s
    s, _ = _lauf(tmp_path / "d", "Z8001 S 1 /N")
    assert "braucht mode_diag.jed" in s, s


def _schritte_vergleichen(log):
    """Pairs (cycle block EMTEST shows, standing line of the emulator) -> number compared, list of differences."""
    zeilen = log.splitlines()
    paare, stand = [], None
    bloecke = cpa.schirme(log)
    for ln in zeilen:
        m = re.search(r"steht: ST=(\w) (R|W) (\w+) (\w+) SN=(\w\w) Adr=(\w{4}) AD=(\w{4})", ln)
        if m:
            stand = m.groups()
            paare.append(stand)
    zeigt = {}
    for b in bloecke:
        t = "\n".join(b)
        for m in re.finditer(r"Zyklus (\d+): .{22}([01]{4})\n  R/W=(\w) B/W=(\w) N/S=(\w) /MREQ=(\w) /DS=L /WAIT=L   "
                             r"SN=(\w\w) Adr=(\w{4}) AD=(\w\w|XX)(\w\w|XX)", t):
            zeigt[int(m.group(1))] = m.groups()[1:]
    fehler = []
    for i, (st, rw, breite, modus, sn, adr, ad) in enumerate(paare, 1):
        if i not in zeigt:
            fehler.append("cycle %d not on the screen" % i)
            continue
        z_st, z_rw, z_bw, z_ns, z_mreq, z_sn, z_adr, hi, lo = zeigt[i]
        soll = (int(st, 16), "H" if rw == "R" else "L", "H" if breite == "Byte" else "L",
                "H" if modus == "Norm" else "L", "L" if int(st, 16) >= 8 else "H", sn, adr)
        ist = (int(z_st, 2), z_rw, z_bw, z_ns, z_mreq, z_sn, z_adr)
        if soll != ist:
            fehler.append("cycle %d: model %s, EMTEST %s" % (i, soll, ist))
        for halb, gezeigt in ((ad[:2], hi), (ad[2:], lo)):
            if gezeigt != "XX" and gezeigt != halb:
                fehler.append("cycle %d: data model %s, EMTEST %s%s" % (i, ad, hi, lo))
    return len(paare), fehler


@gast
@pytest.mark.parametrize("nr", [1, 2, 3, 4, 5, 6])
def test_einzelschritt_tabelle_gleich_modell(tmp_path, nr):
    _gast()
    b = _bau()
    n = sum(w + len(d) for item in b.SPEC[nr][1] + (b.TAIL if nr != 6 else []) if item != "normal"
            for w, d in [item]) + b.RESET_CYCLES
    schritte = ['gscreen "Zyklus 1:" 400000000']
    for i in range(2, n + 1):
        schritte += ["dev em", "screen", "keys \\s", 'gscreen "Zyklus %d:" 40000000' % i]
    schritte += ["dev em", "screen"]
    if nr == 6:                             # the last cycle is the violation: EMTEST asks for the LED SEGT
        schritte += ["keys u", "g 4000000"]
    schritte += ["keys r", 'gscreen "EMTEST beendet" 400000000', "screen"]
    letzter, log = _lauf(tmp_path, "Z8001 S %d" % nr, vor=["emdiag on"], schritte=schritte)
    anzahl, fehler = _schritte_vergleichen(log)
    assert anzahl == n, (anzahl, n, letzter)
    assert not fehler, "\n".join(fehler[:10])
    assert "U8001 hat den Bus zurueckgegeben" in letzter and "FEHLER" not in letzter, letzter


@gast
def test_bedienung_menue_erkennen_schleifen(tmp_path):
    """Without arguments: variant question, menu, a stage with questions and page stops, detection, the four
    oscilloscope loops (ended by a key), quit."""
    w = lambda text, takte=400_000_000: 'gscreen "%s" %d' % (text, takte)
    schritte = [w("Variante / Aufbaustand"), "keys 3", w("Wahl:"),
                "keys 1", w("(J/N/U=unklar)"), "keys j", w("Ist sie jetzt aus?"), "keys j", w("-- Taste --"), "screen",
                "keys \\s", "g 20000000",
                "keys e", w("Fehlende Antworten"), "screen", w("-- Taste --"), "keys \\s", "g 20000000"]
    for loop, marke in (("a", "M-A:"), ("b", "M-B:"), ("c", "M-C:"), ("d", "M-D:")):
        schritte += ["keys o", w("D (U8001):"), "keys " + loop, w(marke), "g 30000000", "screen", "keys x", w("Wahl:"),
                     "g 4000000"]
    schritte += ["keys q", w("EMTEST beendet"), "screen"]
    letzter, log = _lauf(tmp_path, "", schritte=schritte)
    alle = "\n".join("\n".join(b) for b in cpa.schirme(log))
    assert "Stufe bestanden" in alle, alle
    assert re.search(r"U8001 laeuft +-> ja", alle) and re.search(r"Attributspeicher +-> ja", alle), alle
    for marke in ("M-A:", "M-B:", "M-C:", "M-D:"):
        assert marke in alle
    assert "FEHLER" not in alle and "EMTEST beendet" in letzter, letzter


@gast
def test_dauerlauf_zaehlt_durchlaeufe_und_fehler(tmp_path):
    def lauf(unter, vor):
        schritte = ['gscreen "Durchlaeufe: 2" 4000000000', "keys x", 'gscreen "EMTEST beendet" 4000000000', "screen"]
        return _lauf(tmp_path / unter, "Z8001 D /N /S", vor=vor, schritte=schritte)[0]
    s = lauf("heil", [])
    assert "Dauerlauf beendet" in s and "fehlerhafte Stufen: 0" in s, s
    s = lauf("fehler", ["emstoer att 1"])
    assert "fehlerhafte Stufen: 0" not in s and "fehlerhafte Stufen:" in s, s


@gast
def test_einzelschritt_auch_mit_stehendem_ph(tmp_path):
    """PH of mode_diag keeps its value through reset: after an odd number of steps the next run must still stand
    at the very first cycle (FCW fetch at 0002)."""
    w = lambda text, takte=400_000_000: 'gscreen "%s" %d' % (text, takte)
    schritte = [w("Zyklus 1:"), "keys \\s", w("Zyklus 2:"), "keys x", w("EMTEST beendet"), "g 8000000",
                emtest_lauf.tasten("EMTEST Z8001 S 1"), "g 40000000", "dev em", "screen"]
    letzter, log = _lauf(tmp_path, "Z8001 S 1", vor=["emdiag on"], schritte=schritte)
    stand = [ln for ln in log.splitlines() if "steht:" in ln]
    assert stand and "Adr=0002" in stand[-1], (stand, letzter)
    assert "Zyklus 1:" in letzter and "FEHLER" not in letzter, letzter


# -------------------- 4 MB and 8 MHz -------------------------------------------
def _gast4m():
    _gast()
    with open(emu.binary("k1520dbg"), "rb") as f:
        if b"em1024+mapper+4m" not in f.read():
            pytest.skip("this emulator has no EM1024 with 4 MB")


GROESSEN = [("em1024+mapper", 1), ("em1024+mapper+4m", 4)]


@gast
@pytest.mark.parametrize("mhz", ["4", "8"])
@pytest.mark.parametrize("em,mb", GROESSEN, ids=["1MB", "4MB"])
def test_groesse_und_takt_der_heilen_karte(tmp_path, monkeypatch, em, mb, mhz):
    """All stages with random power-on contents: size found by stage 4 and 9, clock measured by stage 6."""
    _gast4m()
    monkeypatch.delenv("EMTEST_MHZ", raising=False)
    _mit_option(monkeypatch, "--em-mhz", mhz, "--em-zufall", str(40 + mb + int(mhz)))
    s, _ = _lauf(tmp_path, "VOLL A /N /S /%d" % mb, em=em, gide=True)
    zeile = " ".join(s.replace("\n", "").split())          # the final line wraps at 80 columns
    assert "ALLE Stufen bestanden, Variante VOLL, %d MB, U8001 %s MHz" % (mb, mhz) in zeile and "FEHLER" not in s, s


@gast
def test_takt_7_37_mhz_gilt_als_8(tmp_path, monkeypatch):
    _gast()
    monkeypatch.delenv("EMTEST_MHZ", raising=False)
    _mit_option(monkeypatch, "--em-mhz", "7")
    s, _ = _lauf(tmp_path, "Z8001 6 /N")
    assert "U8001 mit 8 MHz (oder 7,37)" in s and "Stufe bestanden" in s, s


@gast
def test_takt_ohne_u8001_nicht_messbar(tmp_path):
    """mode_diag holds the U8001 in every cycle: stage 6 says so and does not fail."""
    s, _ = _lauf(tmp_path, "Z8001 6 /N", vor=["emdiag on"])
    assert "nicht messbar" in s and "Stufe bestanden" in s, s


@gast
def test_taktmessung_laesst_den_speicher_stehen(tmp_path):
    """Stage 6 borrows the first cells of segment 0 for the loop of the U8001 and puts them back."""
    _gast()
    muster = " ".join("%02X" % ((i * 7 + 3) & 0xFF) for i in range(32))
    schritte = ['gscreen "EMTEST beendet" 400000000', "d em:00000 32", "screen"]
    s, log = _lauf(tmp_path, "Z8001 6 /N", vor=["e em:00000 " + muster], schritte=schritte)
    assert "U8001 mit" in s, s
    bytes_ = []
    for ln in log.splitlines():
        m = re.match(r"\s*(?:em:)?0{3,4}[01]0:?((?:\s+[0-9A-Fa-f]{2}){16})", ln)
        if m:
            bytes_ += m.group(1).split()
    assert " ".join(bytes_).upper() == muster, log[-3000:]


@gast
@pytest.mark.parametrize("stufe", [4, 9])
def test_4mb_stufe_allein_lange_form(tmp_path, monkeypatch, stufe):
    """The long form over all four megabytes (March C- / every word of every page through the mapper)."""
    _gast4m()
    _mit_zufall(monkeypatch, 200 + stufe)
    s, log = _lauf(tmp_path, "VOLL %d /N" % stufe, em="em1024+mapper+4m", takte=6_000_000_000, frist=3600)
    alle = "\n".join("\n".join(b) for b in cpa.schirme(log))
    assert "Stufe bestanden" in s and "FEHLER" not in alle and "Speicher: 4 MB" in alle, s


def _verfaelscht(tmp_path, suche, ersatz):
    """A copy of emtest.com with one unique byte string replaced -> its path."""
    with open(emtest_lauf.COM, "rb") as f:
        d = f.read()
    assert d.count(suche) == 1, suche.hex()
    ziel = tmp_path / "emtest.com"
    ziel.write_bytes(d.replace(suche, ersatz))
    return ziel


MBBITS = bytes([0x00, 0x08, 0x10, 0x18])            # B0H bits 3, 4 of megabyte 0..3
MAPP = bytes.fromhex("07050018")                    # U8001: and r5,#%0018 (MA20/MA21 of a mapper entry)

# (id, stage, emulated card, option, table of the U880 or None, mask of the mapper entry or None, text)
ROT4M = [
    # a 4 MB board on which only 1 MB answers
    ("nur_1mb_antwortet", 4, "em1024+mapper", "/4", None, None, "Groesse in MB"),
    ("u880_ohne_ma20_ma21_erwartet_4", 4, "em1024+mapper+4m", "/4", [0, 0, 0, 0], None, "Groesse in MB"),
    ("u880_ohne_ma20_ma21", 9, "em1024+mapper+4m", "", [0, 0, 0, 0], None, "uneins"),
    ("u880_ma20_fehlt", 4, "em1024+mapper+4m", "", [0, 0, 0x10, 0x10], None, "TP301/TP302"),
    ("u880_ma21_fehlt", 4, "em1024+mapper+4m", "", [0, 8, 0, 8], None, "TP301/TP302"),
    ("u880_ma20_fest_1", 4, "em1024+mapper+4m", "", [8, 8, 0x18, 0x18], None, "TP301/TP302"),
    ("u880_ma21_fest_1", 4, "em1024+mapper+4m", "", [0x10, 0x18, 0x10, 0x18], None, "TP301/TP302"),
    ("u880_ma20_ma21_kurzschluss", 4, "em1024+mapper+4m", "", [0, 0, 0, 0x18], None, "TP301/TP302"),
    # R303 and R304 crossed: self-consistent for the U880, seen only against the mapper
    ("u880_ma20_ma21_vertauscht", 9, "em1024+mapper+4m", "", [0, 0x10, 8, 0x18], None, "uneins"),
    # the mapper side: the pages written and read back through the map already collide
    ("mapper_ohne_ma20_ma21", 9, "em1024+mapper+4m", "", None, 0x00, "Verdacht: MA20/MA21"),
    ("mapper_ma20_fehlt", 9, "em1024+mapper+4m", "", None, 0x10, "Verdacht: MA20/MA21"),
    ("mapper_ma21_fehlt", 9, "em1024+mapper+4m", "", None, 0x08, "Verdacht: MA20/MA21"),
]


@gast
@pytest.mark.parametrize("stufe,em,option,tabelle,maske,text", [r[1:] for r in ROT4M], ids=[r[0] for r in ROT4M])
def test_fehler_an_ma20_ma21_schlaegt_an(tmp_path, stufe, em, option, tabelle, maske, text):
    _gast4m()
    com = None
    if tabelle is not None:
        com = _verfaelscht(tmp_path, MBBITS, bytes(tabelle))
    if maske is not None:
        com = _verfaelscht(tmp_path, MAPP, MAPP[:3] + bytes([maske]))
    s, _ = _lauf(tmp_path, "Z8001 %d /N /S %s" % (stufe, option), em=em, com=com)
    assert "FEHLER" in s and text in s, s
    assert "Stufe bestanden" not in s, s


@gast
@pytest.mark.parametrize("bit", [3, 4])
def test_mapper_schutz_ram_ma20_ma21_fest(tmp_path, bit):
    """Bit 3/4 of the protection RAM stuck at 0: already the table test of stage 9 reports it."""
    _gast4m()
    s, _ = _lauf(tmp_path, "Z8001 9 /N /S", em="em1024+mapper+4m", vor=["emstoer prot %d" % bit])
    assert "FEHLER" in s and "U505/U506" in s and "Stufe bestanden" not in s, s
