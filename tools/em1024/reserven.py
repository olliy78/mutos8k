#!/usr/bin/env python3
"""Cross-check of the two timing analyses of the EM1024/MMU board (emulator stage N6).

  reserven.py [--build DIR] [--tempo 7|8] [--sonde]

Static worst case: laufzeit.py with the routed trace lengths.  Dynamic: margins the net model of the emulator measures
when its bus adapter runs with delays, mode lang.  A measured margin must not be smaller than the static one, unless the pair is
listed in ERKLAERT with its reason.  Runs the test binaries of an emulator build (--build, default $K1520EMU/build).
Exit 0 ok, 1 unexplained pair, 77 binaries missing.

--sonde compares the fault probe instead: how much slower a part must be until the net model reports it, against how
much slower until one static check turns negative.  The model judges real edges, so it must not report earlier than the
static worst case (exit 1 otherwise).  --tempo takes the U8001 side at 7.3728 or 8 MHz with its faster parts."""
import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import subprocess
import sys

HIER = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), str(HIER.parent)]
import laufzeit  # noqa: E402

LEITUNGEN = HIER.parents[1] / "em1024mmu" / "kicad" / "layout170" / "leitungen.json"
# name of the adapter's check -> static checks that judge the same sampling edge (the smallest one counts)
PAARE = {
    "Z-RD": ("Z-RD", "Z-RD-MAP", "Z-RD-DS"),        # data stable before T3 falling, whatever made it late
    "Z-TAB-RD": ("Z-TAB-RD", "Z-TAB-RD-DS"),
    **{n: (n,) for n in ("Z-SEGT", "Z-VI", "Z-IO-RD", "Z-WAIT", "K-RD", "K-MEMDI", "K-RDY", "K-IO-RD", "K-IO-PIO", "K-IO-RDY",
                         "K-PIO-CS", "K-PIO-IORQ", "K-PIO-RD", "K-INTA", "I-RD", "I-RTC-RD")},
}
# name -> (largest accepted shortfall in ns, reason).  A larger one is reported as unexplained again.
IORQ = ("adapter applies tD(AD) max 230 ns AND taIO 300 ns after it, so /IORQ comes at 530 ns; laufzeit.py takes tc + tIOf_r = 527 ns "
        "(the two limits of the bus standard contradict each other by 3 ns)")
ERKLAERT = {
    "K-PIO-IORQ": (3.0, IORQ),
    "K-IO-RD": (1.5, IORQ),
    "K-IO-PIO": (1.5, IORQ),
    "I-RD": (1.5, IORQ),
    "I-RTC-RD": (1.5, IORQ),
    "K-IO-RDY": (18.5, "measured on an OUT cycle, which laufzeit.py does not check (its K-IO-RDY is a read): /WR follows the data "
                       "(tdIO after 527 ns), /RDY depends on that strobe; on IN cycles the shortfall is the 1.3 ns of /IORQ"),
}
LAEUFE = (("schatten_em", "*"), ("schatten_em16", "*"), ("schatten_mapper", "*"), ("mapperprogramm", "*TabellenSeitenSchutz"),
          ("gide", "*"), ("zeitlauf", "*ReserveTabelle/{mhz}MHz"))
ZEILE = re.compile(r"(?:^\s*|lang\s+)Reserve ([A-Z0-9-]+):?\s+(-?[0-9.]+) ns", re.M)


def lauf(build, tempo, name, filt):
    filt = filt.format(mhz=tempo or 4)
    env = dict(os.environ, EM_NETZ_ZEIT=f"lang,mhz={tempo or 4}", EM_NETZ_BERICHT="1")
    r = subprocess.run([str(build / f"k1520_test_em_netz_{name}"), f"--gtest_filter={filt}"], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, errors="replace", timeout=300)
    text = r.stdout
    leer = not re.search(r"\[  PASSED  \] [1-9]", text)          # a filter that matches nothing also returns 0
    if r.returncode or leer:
        print(f"reserven.py: {name} failed (rc {r.returncode}{', no test ran' if leer else ''})", file=sys.stderr)
    if name == "zeitlauf":          # its lines of the other modes do not count
        text = "\n".join(z for z in text.splitlines() if z.lstrip().startswith("lang "))
    return r.returncode or int(leer), ZEILE.findall(text)


class Langsam(laufzeit.Board):
    """The board with the arcs of some parts slower by `ns`."""
    refs, werte, ns = (), (), 0

    def arcs(self, fest):
        return {src: [(dst, ref, kind, lo, hi + (self.ns if ref in self.refs and kind in self.werte else 0))
                      for dst, ref, kind, lo, hi in liste] for src, liste in super().arcs(fest).items()}


# name in the test output -> parts and data sheet values slowed there
SONDEN = {
    "SRAM U302/U303 aa,ace": (("U302", "U303"), ("aa", "ace")),
    "SRAM U302/U303 oe": (("U302", "U303"), ("oe",)),
    "GAL U301 pd": (("U301",), ("pd",)),
    "GAL U501 pd": (("U501",), ("pd",)),
    "Adress-Latch U407/U408 pd,le": (("U407", "U408"), ("pd", "le")),
    "Puffer U405/U406 pd": (("U405", "U406"), ("pd",)),
    "Mapper-SRAM U505 aa,ace": (("U505",), ("aa", "ace")),
    "Mapper-SRAM U506 aa,ace": (("U506",), ("aa", "ace")),
}


def statisch(daten, mm, refs, werte):
    """(smallest extra delay in ns that makes a static check negative, that check) or (None, None)."""
    b = Langsam(daten, leitungen=mm)
    b.refs, b.werte = refs, werte

    def negativ(ns):
        b.ns = ns
        return next((e.id for p in laufzeit.pruefungen(daten, b) for e in [laufzeit.Ergebnis(p, b)] if e.reserve < 0), None)

    still, laut = 0, 1024
    if not negativ(laut):
        return None, None
    while laut - still > 1:
        m = (still + laut) // 2
        still, laut = (m, laut) if not negativ(m) else (still, m)
    return laut, negativ(laut)


def sonde(build, tempo):
    r = subprocess.run([str(build / "k1520_test_em_netz_zeitlauf"), f"--gtest_filter=*Fehlersonde/{tempo or 4}MHz"], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, errors="replace", timeout=600)
    funde = {n: (int(ns), was) for n, ns, was in re.findall(r"^SONDE (.*); \+(\d+) ns; (.*)$", r.stdout, re.M)}
    if r.returncode or set(funde) != set(SONDEN):
        print(r.stdout, file=sys.stderr)
        return 1
    daten, fehl = laufzeit.lade(tempo=tempo), 0
    mm = json.loads(LEITUNGEN.read_text(encoding="ascii"))
    print(f"{'slowed part':30s} {'static':>7s} {'dynamic':>8s}  first static check / first report of the model")
    for name, (refs, werte) in SONDEN.items():
        s, check = statisch(daten, mm, refs, werte)
        d, was = funde[name]
        frueh = s is None or d < s
        fehl |= frueh
        print(f"{name:30s} {s or '-':>7} {d:>8}  {check} / {was}{'  <- model earlier than static' if frueh else ''}")
    return int(fehl)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", type=pathlib.Path,
                    default=pathlib.Path(os.environ.get("K1520EMU", str(HIER.parents[2] / "a5120emu"))) / "build")
    ap.add_argument("--tempo", choices=("7", "8"))
    ap.add_argument("--sonde", action="store_true")
    a = ap.parse_args()
    if not all((a.build / f"k1520_test_em_netz_{n}").exists() for n, _ in LAEUFE):
        print(f"reserven.py: no net model test binaries in {a.build}", file=sys.stderr)
        return 77
    if a.sonde:
        return sonde(a.build, a.tempo)
    dyn, fehl = {}, 0
    with concurrent.futures.ThreadPoolExecutor(len(LAEUFE)) as pool:
        for rc, werte in pool.map(lambda x: lauf(a.build, a.tempo, *x), LAEUFE):
            fehl |= rc != 0
            for name, ns in werte:
                dyn[name] = min(float(ns), dyn.get(name, 1e9))
    daten = laufzeit.lade(tempo=a.tempo)
    stat = {e.id: e.reserve for e in laufzeit.rechne(daten, leitungen=json.loads(LEITUNGEN.read_text(encoding="ascii")))}
    print(f"{'check':12s} {'static':>8s} {'dynamic':>8s}  note")
    for name, ids in PAARE.items():
        s = min(stat[i] for i in ids)
        if name not in dyn:
            print(f"{name:12s} {s:8.1f} {'-':>8s}  not sampled by these runs")
            continue
        note = ""
        if dyn[name] < s - 0.05:
            grenze, note = ERKLAERT.get(name, (0.0, ""))
            if s - dyn[name] > grenze + 0.05:
                note, fehl = "UNEXPLAINED: dynamic below static", 1
        print(f"{name:12s} {s:8.1f} {dyn[name]:8.1f}  {note}")
    print("only in the adapter: " + ", ".join(f"{n} {v:.1f}" for n, v in sorted(dyn.items()) if n not in PAARE))
    return int(fehl)


if __name__ == "__main__":
    sys.exit(main())
