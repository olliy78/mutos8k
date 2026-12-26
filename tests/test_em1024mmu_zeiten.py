"""The generated timing table of the C++ net model (tools/em1024/cpp.py, em1024_zeiten.gen.{h,cpp}): complete, and the
load surcharge the model computes from it equals laufzeit.Board.derating().  Needs no emulator; that the files in the
emulator are up to date is checked by test_em1024mmu_netzgleich.py."""
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
sys.path.insert(0, str(ROOT / "tools"))
import cpp  # noqa: E402
import laufzeit  # noqa: E402
import netzliste  # noqa: E402

AUSGAENGE = ("output", "tri_state", "bidirectional", "open_collector")


class Tabelle:
    """em1024_zeiten.gen.cpp read back."""

    def __init__(self, text, name="VOLL"):
        werte = {i: {n: (int(a), int(b)) for n, a, b in re.findall(r'\{"(\w+)", (\d+), (\d+)\}', body)}
                 for i, body in re.findall(r"const Zeitwert (\w+)\[\] = \{\n(.*?)\n\};", text, re.S)}

        def feld(name):
            return re.search(r"const \w+ %s\[\] = \{\n(.*?)\n\};" % name, text, re.S).group(1)

        def gruppen(name):
            out = []
            for key, last, ident, n in re.findall(r'\{"([^"]+)", (\d+), (\w+), (\d+)\}', feld(name)):
                assert len(werte[ident]) == int(n)
                out.append((key, int(last), werte[ident]))
            return out

        self.gruppen, self.bus = gruppen("GRUPPEN"), gruppen("BUS")
        self.teile = {r: self.gruppen[int(i)] for r, i in re.findall(r'\{"(\w+)", &GRUPPEN\[(\d+)\]\}', feld("TEILE_" + name))}
        self.netze = [(int(a), int(b)) for a, b in re.findall(r"\{(\d+), (\d+)\},  //", feld("NETZE_" + name + "_D4"))]
        m = re.search(r"TABELLE_%s = \{TEILE_%s, (\d+), BUS, (\d+), NETZE_%s_D4, ANZAHL_NETZE, (\d+)\};" % (name, name, name), text)
        assert (int(m[1]), int(m[2])) == (len(self.teile), len(self.bus))
        self.ns_je_pf = int(m[3])


@pytest.fixture(scope="module", params=["voll", "em256", "em256_512"])
def modell(request):
    """Table, net numbering and netlist of one of the three assemblies."""
    board = netzliste.bau()
    brett = cpp.bestueckungen(board, netzliste.NETZ)[request.param]
    return Tabelle(cpp.erzeuge(board)[3], request.param.upper()), cpp.Modell(board), brett


def test_every_chip_and_bus_group_has_its_values(modell):
    t, m, board = modell
    daten = laufzeit.lade()
    chips = {r for r, p in board.parts.items() if p.typ.name in cpp.TYPEN or p.typ.name.startswith("GAL_")}
    ohne = {r for r in chips if board.parts[r].typ.name in ("OSC14", "IDE40")}
    assert len(ohne) <= 2 and set(t.teile) == chips - ohne
    for ref, (key, last, werte) in t.teile.items():
        assert daten.teil(board.parts[ref])[0] == key
        assert set(werte) == set(daten.parts[key]), key
        assert last == 10 * daten.last_pf(board.parts[ref])
        for name, w in daten.parts[key].items():
            assert werte[name] == pytest.approx((10 * w.get("wert", w.get("min")), 10 * w.get("wert", w.get("max")))), (key, name)
    assert {k for k, _, _ in t.bus} == set(daten.bus) - {"last"}
    for key, last, werte in t.bus:
        assert last == 0 and werte == {n: (10 * w["wert"],) * 2 for n, w in daten.bus[key].items()}
    assert len(t.netze) == len(m.names)


def test_the_parts_with_clock_or_latch_have_a_minimum_pulse_width(modell):
    t = modell[0]
    for key, _, werte in t.gruppen:
        assert ("tw" in werte) == (key.startswith(("ATF", "74ACT74", "74ACT573", "74ACT574")) or key in
                                   ("74HCT573", "74HCT574", "74HCT273", "74HCT646")), key
        assert ("twr" in werte) == (key.startswith("ATF") or key in ("74ACT74", "74HCT273")), key


def test_the_surcharge_of_every_output_equals_laufzeit(modell):
    t, m, board = modell
    b = laufzeit.Board(laufzeit.lade(), board, leitungen=json.loads(cpp.LEITUNGEN.read_text(encoding="ascii")))
    geprueft = beladen = 0
    for ref, (_, last, _) in t.teile.items():
        p = board.parts[ref]
        for num, (name, art) in p.typ.pins.items():
            if art not in AUSGAENGE:
                continue
            pf, weg = t.netze[m.pinnetz[ref, num]]
            ticks = max(0, pf - last) * t.ns_je_pf / 10 + weg       # pf in 0.1 pF, ns_je_pf in ticks per pF
            # pf and weg are rounded to their tenths: at most 0.005 ns from pf and 0.05 ns from weg
            assert ticks / 10 == pytest.approx(b.derating(b.net(ref, num), p), abs=0.056), (ref, name)
            geprueft += 1
            beladen += pf > last
    assert geprueft > 300 and beladen > 10


def test_the_checksum_covers_the_trace_lengths(tmp_path, monkeypatch):
    alt = cpp.erzeuge()
    mm = json.loads(cpp.LEITUNGEN.read_text(encoding="ascii"))
    mm["AD0"] += 100.0
    neu = tmp_path / cpp.LEITUNGEN.name
    neu.write_text(json.dumps(mm), encoding="ascii")
    monkeypatch.setattr(cpp, "LEITUNGEN", neu)
    text = cpp.erzeuge()
    assert text[:2] == alt[:2] and text[3].split("\n")[2] != alt[3].split("\n")[2]


def test_pruefen_finds_a_stale_timing_table(tmp_path):
    def lauf(*args):
        return subprocess.run([sys.executable, "-I", str(ROOT / "tools/em1024/cpp.py"), "--ziel", str(tmp_path), *args],
                              capture_output=True, text=True, timeout=300)
    assert lauf().returncode == 0 and lauf("--pruefen").returncode == 0
    datei = tmp_path / "em1024_zeiten.gen.cpp"
    datei.write_text(datei.read_text(encoding="ascii").replace('{"pd", ', '{"pd", 1', 1), encoding="ascii")
    r = lauf("--pruefen")
    assert r.returncode == 1 and "em1024_zeiten.gen.cpp" in r.stdout
