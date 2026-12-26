#!/usr/bin/env python3
"""System runs on the net model of the board: MUTOS to the shell and the work tests of a mutos-plus kernel, several side by side.

  systemlauf.py DIR [--mhz 4,8] [--bestueckung voll,voll4m,em256] [--k0 KERNEL] [--gruppen 1,2,3:6,7,10] [--ohne-mutos]
                    [--parallel N] [--zeit SPEC] [--limit S] [--nur-zeigen]

Every cycle of the card EM is compared with the net model (emulator, doc/design/53); with --zeit (the default) windows of it run with delays.
MUTOS: schattenboot.py.  --k0 KERNEL: a kernel for em1024+mapper (built by tools/plus/gastbau.py --ziel em1024) boots over CP/A and runs the
work tests of gastbau.TESTS; not with em256.  The tests are split into groups (numbers from 1, groups apart by ":"), because all of them in
one run take many hours: one run is lost when its limit expires, a small group is not.

Results: DIR/NAME.erg (output, last line "ergebnis ..."); the table at the end is made from them.  A run whose .erg holds "ergebnis ok" is
skipped, so a broken series goes on where it stopped; for a changed circuit take a new DIR.  Exit 0 only if all are ok, 77 without emulator.
Duration on 8 cores, 5 side by side: MUTOS about 25 minutes, a group 1 to 3.5 hours."""
import argparse
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
import emu  # noqa: E402

GRUPPEN = "1,2,3:4,5:6,7,10:8:9,11:12,13,14"
ZEIT = "zufall,saat=7,fenster=2000/60000,neu=500,mreq=1"


def schatten(zeit, bestueckung, mhz):
    """The options of --em-schatten= for one run."""
    return ",".join(x for x in (f"bestueckung={bestueckung}" if bestueckung != "voll" else "", zeit, f"mhz={mhz}" if mhz != "4" else "") if x)


def laeufe(a):
    """-> [(name, command, environment)]"""
    out = []
    for mhz in a.mhz.split(","):
        for b in a.bestueckung.split(","):
            if not a.ohne_mutos:
                em = "em256" if b == "em256" else "em1024+mapper"
                out.append((f"mutos-{b}-{mhz}", [str(HIER / "schattenboot.py"), "--em", em, "--bestueckung", b, "--mhz", mhz, "--zeit", a.zeit], {}))
            if a.k0 and b != "em256":
                for g in a.gruppen.split(":"):
                    name = f"k0-{b}-{mhz}-{g}"
                    out.append((name, [str(HIER / "systemlauf.py"), str(a.dir / name), "--eins", g, "--k0", str(pathlib.Path(a.k0).resolve())],
                                {"MUTOS_SYSTEM": "plus", "MUTOS_EMOPT": f"--em-mhz {mhz} --em-schatten={schatten(a.zeit, b, mhz)}"}))
    return out


def eins(a):
    """One group of work tests in this process."""
    sys.path[:0] = [str(HIER.parent / x) for x in ("plus", "kernel")]
    import cpa_lauf
    import gastbau
    nur = [gastbau.TESTS[int(n) - 1][0] for n in a.eins.split(",")]
    gut = cpa_lauf.boot(str(a.dir), pathlib.Path(a.k0).read_bytes(), em="em1024+mapper", nur=nur)
    log = (a.dir / "boot" / "lauf.log").read_text(errors="replace")
    bericht = re.search(r"Netzschatten: .*(?:\n  .*)*", log)
    print(bericht[0] if bericht else "no report of the shadow")
    return not (gut and bericht and sauber(bericht[0]))


def sauber(text):
    """No deviation in the report of the shadow, and with delays no violated time."""
    return bool("abweichungen=0 konflikte=0 schwingt=0" in text and "abgebrochen" not in text and ("Orte mit Verletzung" not in text or " 0 Orte mit Verletzung" in text))


def ein_lauf(a, name, befehl, umgebung):
    erg = a.dir / f"{name}.erg"
    if erg.exists() and "\nergebnis ok" in erg.read_text(errors="replace"):
        return name, erg
    t0 = time.time()
    with open(erg, "w") as o:
        try:
            r = subprocess.run([sys.executable, "-I", *befehl], stdout=o, stderr=subprocess.STDOUT, env={**os.environ, **umgebung, "K1520EMU_NOBUILD": "1"}, timeout=a.limit)
            wort = "ok" if r.returncode == 0 else f"FEHLER rc={r.returncode}"
        except subprocess.TimeoutExpired:
            wort = "LIMIT"
    with open(erg, "a") as o:
        o.write(f"\nergebnis {wort} {time.time() - t0:.0f} s\n")
    print(f"{name}: {wort}", flush=True)
    return name, erg


def zeile(name, erg):
    t = erg.read_text(errors="replace")
    z, m = re.search(r"zyklen=(\d+) abweichungen=(\d+) konflikte=(\d+)", t), re.search(r"(\d+) Zyklen mit Zeiten, (\d+) Orte", t)
    return f"{name:28} {re.findall(r'^ergebnis (.*)', t, re.M)[-1]:16} cycles {z[1] if z else '-':>10}  deviations {z[2] if z else '-'}  conflicts {z[3] if z else '-'}" \
           f"  timed {m[1] if m else '-':>9}  violated {m[2] if m else '-'}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir", type=pathlib.Path)
    ap.add_argument("--mhz", default="4,8")
    ap.add_argument("--bestueckung", default="voll,voll4m,em256")
    ap.add_argument("--k0", metavar="KERNEL")
    ap.add_argument("--gruppen", default=GRUPPEN)
    ap.add_argument("--ohne-mutos", action="store_true")
    ap.add_argument("--parallel", type=int, default=5)
    ap.add_argument("--zeit", default=ZEIT, help="options of --em-schatten=; empty = no delays")
    ap.add_argument("--limit", type=int, default=28000, help="seconds for one run")
    ap.add_argument("--nur-zeigen", action="store_true", help="print the commands only")
    ap.add_argument("--eins", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.dir = a.dir.resolve()
    if a.eins:
        return eins(a)
    alle = laeufe(a)
    if a.nur_zeigen:
        for name, befehl, umgebung in alle:
            print(name + ":", *(f"{k}='{v}'" for k, v in umgebung.items()), *befehl)
        return 0
    if emu.fehlt():
        print("systemlauf.py: emulator missing", file=sys.stderr)
        return emu.SKIP
    emu.build()                                         # once; the runs do not build (K1520EMU_NOBUILD)
    a.dir.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(a.parallel) as p:
        fertig = [f.result() for f in [p.submit(ein_lauf, a, *x) for x in alle]]
    print(*(zeile(*x) for x in fertig), sep="\n")
    return int(any("\nergebnis ok" not in erg.read_text(errors="replace") for _, erg in fertig))


if __name__ == "__main__":
    sys.exit(main())
