#!/usr/bin/env python3
"""Equality of the two board models: the Python board simulation (tests/test_em1024mmu_schaltplan.py, class Sim)
against the C++ net model of the emulator (core/cards/em_netz).  Stdlib only; recording needs pytest (the test module).

  gleich.py aufzeichnen DATEI [--nur NAME,...] [--zufall N]   run the board tests and N random bus cycles, record them
  gleich.py pruefen [--zufall N]                              record and replay with the emulator's build
  gleich.py fehler [--anzahl N] [--saat S]                    error injection: C++ models from spoiled netlists

The variant em256 runs with its board tests (test_em256, wires in U504) and random cycles of its own ("zufall_em256").

File format: see core/cards/em_netz/nachspiel.h.
"""
import argparse
import functools
import pathlib
import random
import subprocess
import sys
import tempfile

HIER = pathlib.Path(__file__).resolve().parent
ROOT = HIER.parents[1]
for d in (HIER, HIER.parent, ROOT / "tests"):
    sys.path.insert(0, str(d))
import cpp  # noqa: E402
import emu  # noqa: E402
import netzliste  # noqa: E402
import platine  # noqa: E402
import test_em1024mmu_schaltplan as brett  # noqa: E402

PIO_A_DATEN, PIO_B_DATEN, PIO_A_STEUER, PIO_B_STEUER = 0xA8, 0xA9, 0xAA, 0xAB
NameSim = brett.Sim


class Aufzeichnung:
    def __init__(self, f):
        self.f = f
        self.zeilen = 0

    def __call__(self, line):
        self.f.write(line + "\n")
        self.zeilen += 1


class _Ide(dict):
    """The registers of the disk: what a test writes from outside goes into the file."""

    def __init__(self, sim):
        super().__init__()
        self.sim = sim

    def __setitem__(self, key, value):
        if not self.sim.innen and key[0] is not None:
            self.sim.log(f"I {key[0]} {key[1]} {value}")
        super().__setitem__(key, value)


def klasse(log):
    """Sim that records; the PIO is set up with control words."""

    class Rec(NameSim):
        pio_control = True

        def __init__(self, board=None, mode="mode", mdi_crossed=False, ram128=False, jp301=None, variante="voll", ohne=(), draehte=()):
            em256 = variante == "em256"
            if em256 and (board is not None or (ram128, jp301) not in ((True, "2-3"), (False, "1-2"))
                          or {r for r, _, _ in draehte} != {"U502", "U504"}):
                raise ValueError("the C++ model knows em256 only with wires in U502/U504 and the bridge that fits the RAM")
            art = dict(ram128=ram128, jp301=jp301, variante=variante, ohne=ohne, draehte=draehte)
            self.log, self.innen, self.pio_fertig = log, True, False
            self.alt = None
            probe = NameSim(board, mode, mdi_crossed, **art)
            self.namen = list(probe.v)
            log("NETZE " + " ".join(self.namen))
            log(f"B {int(mode == 'mode_diag')} {int(mdi_crossed)} {int(em256)} {int(em256 and not ram128)}")
            super().__init__(board, mode, mdi_crossed, **art)
            ide = _Ide(self)
            ide.update(self.ide)
            self.ide = ide
            self.innen = False

        def drive(self, ref, levels):
            for p, lv in levels.items():
                self.log(f"D {ref} {p} {'z' if lv is None else int(bool(lv))}")
            super().drive(ref, levels)

        def settle(self, check=True):
            innen, self.innen = self.innen, True
            try:
                super().settle(check)
            finally:
                self.innen = innen
                alt = self.alt or [n != netzliste.GND for n in self.namen]
                neu = [bool(self.v.get(n, a)) for n, a in zip(self.namen, alt)]
                self.log(" ".join(["S"] + [str(i) for i, (a, b) in enumerate(zip(alt, neu)) if a != b]))
                self.alt = neu

        def m1(self):
            if not self.pio_fertig:                           # the first one: /M1 alone resets the PIO
                super().m1()
                self.pio_fertig = True
                self.out(PIO_B_DATEN, 0xFF)                   # latched while still inputs: no glitch
                for port, werte in ((PIO_B_STEUER, (0xCF, 0x80)), (PIO_A_STEUER, (0xCF, 0xFF))):
                    for w in werte:
                        self.out(port, w)
            else:                                             # later: an opcode fetch (/M1 with /RD), no reset
                for k in (dict(M1=0), dict(RD=0), dict(RD=1), dict(M1=1)):
                    self.u880(**k)

    return Rec


def _start(sim):
    s = sim()
    s.u880(**sim.IDLE)
    s.u880(RESET=0)
    s.u880(RESET=1)
    s.m1()
    s.clk()
    return s


# board tests that take the fixture s, and those that build their own board
MIT_S = ("test_segment_modes_and_stop", "test_u880_window_reaches_every_segment", "test_attributes_protect_and_read_back",
         "test_latch_b0", "test_single_step_counter", "test_both_processors_see_the_same_cells", "test_status_vector_and_interrupts", "test_mode_switch",
         "test_mapper_and_protection", "test_system_cycles_are_mapped", "test_fault_word", "test_gide_and_rtc", "test_board_is_silent_on_foreign_ports")
OHNE_S = (("test_memory_disable_chain", (False,)), ("test_memory_disable_chain", (True,)), ("test_step_mode_wait", ()),
          ("test_em256", (True, "2-3", False)), ("test_em256", (False, "1-2", False)))


def zufall(s, anzahl, saat):
    """Random bus cycles.  Only the processor that owns the card accesses memory."""
    r = random.Random(saat)
    c = brett.CPU
    brett.window(s, 0, 0)
    n = 0
    while n < anzahl:
        for _ in range(r.randrange(4, 30)):                  # U880 phase
            was = r.randrange(8)
            if was < 3:
                a = brett.window(s, r.randrange(16), r.choice((r.randrange(64), r.randrange(65536))))
                s.poke(a, r.randrange(256)) if was == 0 else s.peek(a)
            elif was == 3:
                s.out(r.choice((0xAC, 0xAD, 0xAF, 0xB0)), r.randrange(256) if was else 0, b=r.randrange(256))
            elif was == 4:
                s.inp(r.choice((0xA8, 0xAC, 0xAD, 0xAE, 0xAF, 0xB0, 0x10, 0xC0)), b=r.randrange(256))
            elif was == 5:
                p = r.randrange(16)                               # GIDE ports (nothing answers in em256)
                s.out(0xD0 + p, r.randrange(256), b=r.randrange(16))
            elif was == 6:
                s.inp(0xD0 + r.randrange(16), b=r.randrange(16))
            else:
                if "X3" in s.b.parts:
                    s.ide[r.randrange(2), r.randrange(8)] = r.randrange(65536)
                s.inp(0xD8 + r.randrange(8))
            n += 1
        s.start16()
        s.z(2, 0, 0x80, r.choice((0x00E0, 0x9600 | r.randrange(32))), mreq=False)
        for _ in range(r.randrange(10, 80)):                 # U8001 phase
            was = r.randrange(10)
            seg = r.choice((r.randrange(16), r.randrange(128), 0x40 | r.randrange(16)))
            adr = r.choice((r.randrange(64), r.randrange(65536), r.randrange(32) << 11))
            data = None if r.random() < 0.5 else r.randrange(65536)
            if was < 6:
                s.z(r.choice((8, 9, 12, 13)), seg, adr, data, byte=r.random() < 0.3, normal=r.random() < 0.4)
            elif was == 6:
                s.mapreg(r.randrange(256))
            elif was == 7:
                s.z(2, 0, r.choice((0x80, 0x40, 0x00, 0x100)), data, mreq=False)
            elif was == 8:
                s.z(r.choice((3, 4, 7)), 0, 0, None, mreq=False)
            else:
                s.clk()
            n += 1
        s.z(4, 0, 0, mreq=False)
        s.stop16()
        s.drive(s.cpuref, {p: None for k in c.values() for p in (k if isinstance(k, tuple) else (k,))})


def aufzeichnen(datei, nur=None, anzahl=500, saaten=(1, 2)):
    """Returns the number of lines; the asserts of the board tests run on the way."""
    with open(datei, "w", encoding="ascii") as f:
        log = Aufzeichnung(f)
        rec = klasse(log)
        brett.Sim = rec                                       # the tests that build their own board use it too
        try:
            for name in MIT_S:
                if nur is None or name in nur:
                    getattr(brett, name)(_start(rec))
            for name, args in OHNE_S:
                if nur is None or name in nur:
                    getattr(brett, name)(*args)
            if nur is None or "zufall" in nur:
                for saat in saaten:
                    zufall(_start(rec), anzahl, saat)
            if nur is None or "zufall_em256" in nur:
                em256 = functools.partial(rec, ram128=True, jp301="2-3", variante="em256", ohne=platine.EM256_OHNE,
                                          draehte=platine.EM256_DRAHT)
                em256.IDLE = rec.IDLE
                for saat in saaten:
                    zufall(_start(em256), anzahl, saat)
        finally:
            brett.Sim = NameSim
        return log.zeilen


def werkzeug():
    """The replay program of the emulator build (builds it if necessary)."""
    return emu.binary("em_netz_werkzeug")


def nachspielen(programm, datei):
    r = subprocess.run([str(programm), "nachspiel", str(datei)], capture_output=True, text=True, timeout=900)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"{programm}: exit {r.returncode}: {r.stderr[-2000:]}")
    zeilen = r.stdout.splitlines()
    zahlen = {k: int(v) for k, v in (x.split("=") for x in zeilen[0].split())}
    return r.returncode == 0, zahlen, zeilen[1:]


# ---- error injection -------------------------------------------------------------------------------------------------
def verderbe(board, rnd):
    """Exchange two signal pins of one chip, or two nets on one pin each of two chips.  Returns a description."""
    chips = [p for p in board.parts.values() if p.typ.name in cpp.TYPEN and p.typ.name not in ("OSC14", "IDE40")]

    def pins(p):
        return [k for k, n in p.nets.items() if n not in (None, netzliste.VCC, netzliste.GND)]

    if rnd.random() < 0.5:
        p = rnd.choice([q for q in chips if len(pins(q)) > 1])
        while True:
            x, y = rnd.sample(pins(p), 2)
            if p.nets[x] != p.nets[y]:
                break
        p.nets[x], p.nets[y] = p.nets[y], p.nets[x]
        return f"{p.ref} pins {p.typ.pins[x][0]} <-> {p.typ.pins[y][0]}"
    while True:
        p, q = rnd.sample(chips, 2)
        x, y = rnd.choice(pins(p)), rnd.choice(pins(q))
        if p.nets[x] != q.nets[y]:
            break
    a, b = p.nets[x], q.nets[y]
    p.nets[x], q.nets[y] = b, a
    return f"nets {a} ({p.ref}.{p.typ.pins[x][0]}) <-> {b} ({q.ref}.{q.typ.pins[y][0]})"


def baue_verdorben(board, arbeit, gemeinsam):
    """em_netz_werkzeug with a generated model of `board`; returns the program."""
    e = pathlib.Path(emu.emulator())
    cpp.schreibe(arbeit, cpp.erzeuge(board))
    netz = e / "core" / "cards" / "em_netz"
    cxx = ["g++", "-std=c++17", "-O1", "-I", str(netz), "-I", str(e)]
    subprocess.run(cxx + ["-c", str(arbeit / "em1024_netz.gen.cpp"), "-o", str(arbeit / "gen.o")], check=True, timeout=600)
    subprocess.run(cxx + ["-c", str(netz / "nachspiel.cpp"), "-iquote", str(arbeit), "-o", str(arbeit / "nach.o")], check=True, timeout=600)
    subprocess.run(["g++", "-o", str(arbeit / "werkzeug"), str(arbeit / "gen.o"), str(arbeit / "nach.o")] + gemeinsam, check=True, timeout=600)
    return arbeit / "werkzeug"


def gemeinsame_objekte(arbeit):
    """The hand written parts of the model, compiled once."""
    e = pathlib.Path(emu.emulator())
    netz = e / "core" / "cards" / "em_netz"
    quellen = [netz / n for n in ("kern.cpp", "bausteine.cpp", "gal22v10.cpp", "u855.cpp", "werkzeug.cpp", "tempo.cpp")]
    out = []
    for q in quellen:
        o = arbeit / (q.stem + ".o")
        subprocess.run(["g++", "-std=c++17", "-O1", "-I", str(e), "-c", str(q), "-o", str(o)], check=True, timeout=600)
        out.append(str(o))
    emu.build()
    out += [str(next((e / "build").rglob(f"lib{n}.a"))) for n in ("k1520_pio", "k1520_logger")]
    return out + ["-pthread"]


def fehler(datei, anzahl, saat, arbeit):
    """[(description, noticed)] for `anzahl` spoiled models replaying `datei`."""
    rnd = random.Random(saat)
    arbeit = pathlib.Path(arbeit)
    gemeinsam = gemeinsame_objekte(arbeit)
    out = []
    for k in range(anzahl):
        board = netzliste.bau()
        was = verderbe(board, rnd)
        ziel = arbeit / f"f{k}"
        ziel.mkdir()
        try:
            programm = baue_verdorben(board, ziel, gemeinsam)
        except netzliste.Error as e:
            out.append((was, f"generator: {e}"))
            continue
        gleich, zahlen, meldungen = nachspielen(programm, datei)
        out.append((was, None if gleich else " ".join(f"{n}={zahlen[n]}" for n in ("abweichungen", "konflikte", "schwingt"))))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("befehl", choices=("aufzeichnen", "pruefen", "fehler"))
    ap.add_argument("datei", nargs="?")
    ap.add_argument("--nur")
    ap.add_argument("--zufall", type=int, default=500)
    ap.add_argument("--anzahl", type=int, default=40)
    ap.add_argument("--saat", type=int, default=1)
    a = ap.parse_args()
    if a.befehl != "aufzeichnen" and emu.fehlt():
        print("gleich.py: emulator not found", file=sys.stderr)
        return emu.SKIP
    with tempfile.TemporaryDirectory(prefix="emnetz-") as tmp:
        datei = a.datei or str(pathlib.Path(tmp) / "reize.txt")
        nur = a.nur.split(",") if a.nur else None
        if a.befehl == "aufzeichnen":
            print(f"{datei}: {aufzeichnen(datei, nur, a.zufall)} lines")
            return 0
        aufzeichnen(datei, nur, a.zufall)
        if a.befehl == "pruefen":
            gleich, zahlen, meldungen = nachspielen(werkzeug(), datei)
            print(" ".join(f"{k}={v}" for k, v in zahlen.items()))
            print("\n".join(meldungen))
            return 0 if gleich else 1
        ergebnis = fehler(datei, a.anzahl, a.saat, tmp)
        for was, wie in ergebnis:
            print(f"{'noticed    ' if wie else 'NOT noticed'} {was}" + (f"  ({wie})" if wie else ""))
        print(f"{sum(1 for _, w in ergebnis if w)} of {len(ergebnis)} noticed")
        return 0


if __name__ == "__main__":
    sys.exit(main())
