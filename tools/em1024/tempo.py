#!/usr/bin/env python3
"""U8001 bus timing by speed grade and clock, from the Zilog data book.  Stdlib only.

  tempo.py [--grad 4|6|10] [--mhz 8]     print the values as laufzeiten.json holds them

Source: Zilog Z8000 Family Data Book, November 1988, AC characteristics of the Z8001/2 (p.159-160) and their equations
(p.161), read from the scan.  Numbers = line numbers of that table (the same as in table 10.1 of the U8001 data sheet).
laufzeiten.json holds the results for the 4 MHz board ("bus.u8001") and for each tempo ("tempo.N.u8001");
tests/test_em1024mmu_tempo.py compares them with this module.
"""
import argparse

GRADE = (4, 6, 10)
# values that do not depend on the clock: name -> (number, value for each grade)
FEST = {
    "tdC_SN": (6, (130, 110, 90)), "tdC_SNn": (7, (20, 10, 0)), "tdC_A": (9, (100, 75, 55)), "tdC_Az": (10, (65, 55, 50)),
    "tsDR": (12, (30, 20, 10)), "tdC_DW": (14, (100, 75, 60)), "tdC_MRf": (18, (80, 70, 50)), "tdC_MRr": (23, (80, 60, 50)),
    "tdC_ASf": (24, (80, 60, 45)), "tdC_ASr": (26, (90, 80, 45)), "tdC_DSr": (34, (70, 65, 50)), "tdC_DSRf": (37, (120, 85, 65)),
    "tdC_DSWf": (39, (95, 80, 65)), "tdC_DSIf": (42, (120, 90, 65)), "tdC_DSAf": (45, (120, 85, 70)), "tdC_S": (47, (110, 85, 65)),
    "tsRES": (49, (180, 70, 50)), "tsNVI": (53, (110, 50, 40)), "tsSEGT": (55, (70, 55, 40)), "tsWAIT": (62, (50, 30, 20)),
    "thWAIT": (63, (10, 10, 5)), "tdC_BAKr": (66, (100, 75, 65)),
}
# values that do: name -> (number, clock periods, half waves, what is subtracted for each grade).  A half wave is TwCh or TwCl; both
# have the same smallest width.  No.48 at 10 MHz: the equation (-30) is stricter than the table (20 ns at TwCh = 40); the equation counts.
FORMEL = {
    "tdA_DR": (11, 2, 1, (130, 95, 60)), "tdDS_A": (13, 0, 1, (25, 25, 20)), "tdDW_DS": (16, 1, 1, (60, 40, 30)),
    "tdA_MR": (17, 0, 1, (50, 35, 20)), "tdMR_A": (20, 0, 1, (35, 35, 20)), "tdDW_DSW": (21, 0, 1, (50, 35, 25)),
    "tdA_AS": (25, 0, 1, (50, 35, 20)), "tdDS_AS": (28, 0, 1, (35, 35, 25)), "tWAS": (29, 0, 1, (20, 15, 10)),
    "tdAS_A": (30, 0, 1, (35, 25, 20)), "tdAS_DSR": (32, 0, 1, (25, 15, 10)), "tdDSR_DR": (33, 1, 1, (150, 105, 70)),
    "tdDS_DW": (35, 0, 1, (30, 25, 15)), "tdA_DSR": (36, 1, 0, (70, 55, 35)), "tWDSR": (38, 1, 1, (80, 50, 30)),
    "tWDSW": (40, 1, 0, (65, 55, 25)), "tdDSI_DR": (41, 2, 0, (170, 120, 80)), "tWDS": (43, 2, 0, (90, 75, 40)),
    "tdAS_DSA": (44, 4, 1, (40, 40, 30)), "tdDSA_DR": (46, 2, 1, (150, 105, 75)), "tdS_AS": (48, 0, 1, (55, 40, 30)),
    "tdDS_S": (69, 0, 1, (25, 15, 10)),
}
TCC = (250, 165, 100)                       # no.1, shortest clock cycle
TW = (105, 70, 40)                          # no.2, 3, shortest high and low time
SCHIEFE = 10.0                              # ASSUMED: the high and the low time are at most this much shorter than half a cycle


def u8001(grad, tcc, tw=None):
    """{name: ns} for a CPU of the grade at the clock cycle tcc; tw = shortest high and low time of the clock."""
    k = GRADE.index(grad)
    tw = tcc / 2 - SCHIEFE if tw is None else tw
    if tcc < TCC[k] or tw < TW[k]:
        raise ValueError(f"{grad} MHz grade: cycle {tcc} ns, half wave {tw} ns are too short")
    out = {"tcc": tcc, "twch": tw}
    out.update({n: w[k] for n, (_, w) in FEST.items()})
    out.update({n: a * tcc + b * tw - w[k] for n, (_, a, b, w) in FORMEL.items()})
    return {n: int(v) if v == int(v) else v for n, v in out.items()}


def nummer(name):
    return {"tcc": 1, "twch": 2}.get(name) or (FEST.get(name) or FORMEL[name])[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--grad", type=int, choices=GRADE, default=10)
    ap.add_argument("--mhz", type=float, default=8.0)
    a = ap.parse_args()
    for n, v in sorted(u8001(a.grad, 1000 / a.mhz).items(), key=lambda x: nummer(x[0])):
        print(f"{nummer(n):3d}  {n:10s} {v:7.1f}")


if __name__ == "__main__":
    main()
