#!/usr/bin/env python3
"""Plan 60 R6, group LAST: user space as load for the candidate kernel.

  kregress_last.py erg --kernel FILE --arbeit DIR [NAME ...]   guest tests of the V7 additions (tools/userspace/erg.py test NAME), all when no NAME
  kregress_last.py xcc --kernel FILE --arbeit DIR [NAME ...]   rebuild programs with xcc in the guest and compare them byte for byte with the
                                                              shipped originals (tools/userspace/pipeline.py, the logic of `xccalle`)
  kregress_last.py liste                                       the default lists (host)
  --em em1024+mapper (plan 61, the EM1024 kernel): boot over CP/A on that board instead of UDOS on the EM256.

The two tools call the guest through gast_as.gast_befehle (UDOS boot, the original kernel from the delivered boot disk).  Neither may be changed
for this, so this wrapper replaces gast_as.gast_befehle IN THIS PROCESS by a version whose default boot disk carries the candidate kernel
(gastbau.ladediskette: the delivered load disk with `mutos_1216` exchanged); everything else of the two tools runs unchanged.  Output: one line per
program `RESULT <group> <name> ok|FAIL <detail>`, last line `LAST <group>: n ok, m FAIL`.  Exit 0 = all ok, 1 = a failure, 77 = emulator missing.
Several processes may run side by side (the programs are independent; each works in its own folder below userspace/<...>/NAME/work).
"""
import argparse
import functools
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
sys.path.insert(0, os.path.dirname(HIER))
import pfade  # noqa: E402  (tools/pfade.py, plan 66)

# xcc subset (plan 60 section 3: "xccalle subset"): programs that pipeline.XCC_GLEICH measured byte-identical (doc/userspace/wk_w10al.md), small and
# quick (single module, 2-4 min each) plus one medium one; the full list is `pipeline.py xccalle` (~2 h) and not a regression job.
XCC_TEIL = ("echo", "wc", "cat", "df", "size", "ls", "cmp", "dd", "date", "ar", "ed")


# Programs whose source on mutos-plus differs from the original on purpose (plan 53 B2a step 3: dd.c `exit(1)`, ed.c `?MEM?` check; plan 50 R4: date.c years from 2000).  The xcc check compares with
# the SHIPPED binaries byte for byte, so it builds the unchanged text (the state of `main`, copied to tests/data/xcc_original/; tests/test_plus_kregress.py
# keeps the copies tied to the plus sources: they may differ only in the lines marked `mutos-plus`).
XCC_ORIGINAL = {"date": "tests/data/xcc_original/date.c", "dd": "tests/data/xcc_original/dd.c", "ed": "tests/data/xcc_original/ed.c",
                "size": "tests/data/xcc_original/size.c"}          # size: plan 68 F1, the new a.out formats


# Programs whose expected output (test/erwartet.txt) was recorded on the ORIGINAL kernel and which a mutos-plus kernel answers differently on purpose
# (plan 60 section 2 rule 1): the output must be exactly this one (uname: identification string of the kernel, K9.3/K9.5; measured 2026-12-12).
BEKANNT_PLUS = {"uname": "MUTOS-PLUS 1.0\nr=0\nMUTOS-PLUS 1.0 4\na r=0\nfalsch r=2\n"}

# Plan 61: the same for the EM1024 kernel (board em1024+mapper), where the values are counters and therefore matched as a pattern.
# kstat: expected.txt was recorded on a kernel without the export table (message, exit 1, command not run); the EM1024 kernel exports
# its counters, so `kstat` prints the five lines and `kstat ls` runs ls (its counters go to stderr).
BEKANNT_EM1024 = {"kstat": re.compile(r"bread +[0-9]+\ncache hits +[0-9]+( +[0-9]+%)?\ndelayed writes +[0-9]+\nswap outs +[0-9]+\n"
                                      r"swap ins +[0-9]+\n"
                                      r"(?:disk reads +[0-9]+\ndisk hits +[0-9]+( +[0-9]+%)?\ndisk drops +[0-9]+\ndisk cache +[0-9]+ pages (?:on|off)\n)?"      # plan 71 C5
                                      r"r=0\naus\.err\naus\.txt\ncmd r=0\n\Z")}


# Plan 68 M7c: the usr disk of the EM1024 runs carries the c2 of mutos-plus (basisbau.usr_em1024), so the programs that look at that disk show
# another size and mode of /usr/lib/c2 and other block counts.  (pattern in the expected output, pattern the output may have there).
C2_EM1024 = {"find": [(r"(?m)^total 337$", r"total 3\d\d"), (r"(?m)^-rwxr-x--x 1 root    18976 Mar 17  1987 c2$", r"-rwxr-xr-x 1 root +\d+ Jan  1  1987 c2"),
                      (r"(?m)^/usr/lib/c2\n", r"(?:/usr/lib/c2\n)?")],
             "fsck": [(r"479 blocks 8 free", r"4\d\d blocks \d+ free")],
             "quot": [(r"(?m)^  469\troot$", "  4\\d\\d\troot")]}


def c2_muster(name, soll):
    """Compiled pattern of the expected output SOLL of program NAME for the usr disk with the c2 of mutos-plus."""
    teile, namen = [(soll, None)], C2_EM1024[name]
    for alt, neu in namen:
        weiter = []
        for t, muster in teile:
            if muster is not None:
                weiter.append((t, muster))
                continue
            p = 0
            for m in re.finditer(alt, t):
                weiter += [(t[p:m.start()], None), (m.group(), neu)]
                p = m.end()
            weiter.append((t[p:], None))
        teile = weiter
    return re.compile("".join(re.escape(t) if muster is None else muster for t, muster in teile) + r"\Z")


def bekannt(name, ist, em=None, soll=None):
    """Note for a known difference of the candidate kernel if the output IST of program NAME is the expected one, else None."""
    if BEKANNT_PLUS.get(name) == ist:
        return "known difference of the mutos-plus kernel: output as expected for it"
    if em == "em1024+mapper" and name in BEKANNT_EM1024 and BEKANNT_EM1024[name].match(ist):
        return "known difference of the EM1024 kernel: output as expected for it"
    if em == "em1024+mapper" and name in C2_EM1024 and soll is not None and c2_muster(name, soll).match(ist):
        return "known difference of the usr disk with the c2 of mutos-plus"
    return None


def kandidat_einsetzen(kernel_pfad, arbeit, em=None):
    """Replace gast_as.gast_befehle by a version that boots the candidate kernel (default boot_hfe = load disk with it).
    em other than None/em256 (plan 61): the candidate boots over CP/A on that board (cpa_lauf.gast_as_umstellen)."""
    import gast_as
    if em and em != "em256":
        import cpa_disk
        import cpa_lauf
        lade = cpa_disk.bootdiskette(os.path.join(arbeit, "lade"), kernel=os.path.abspath(kernel_pfad))
        cpa_lauf.gast_as_umstellen(lade, em)
        return lade
    import gesamtbau
    lade = gesamtbau.ladediskette(os.path.join(arbeit, "lade"), open(kernel_pfad, "rb").read())
    orig = gast_as.gast_befehle

    @functools.wraps(orig)
    def mit_kandidat(*a, **k):
        if k.get("boot_hfe") is None and len(a) < 8:
            k["boot_hfe"] = lade
        return orig(*a, **k)
    gast_as.gast_befehle = mit_kandidat
    return lade


def cmd_erg(a):
    import erg
    namen = a.namen or erg.programme()
    ok = fail = 0
    for n in namen:
        try:
            rc = erg.test(n)
        except SystemExit as e:
            print("%s: %s" % (n, e))
            rc = 2
        zusatz = ""
        if rc == 1 and (n in BEKANNT_PLUS or n in BEKANNT_EM1024 or n in C2_EM1024):
            ist = open(erg.pfad(n, "work", "test", n + ".ist"), encoding="latin-1").read().replace("\r", "")
            with open(erg.pfad(n, "test", "erwartet.txt"), encoding="latin-1") as f:
                grund = bekannt(n, ist, a.em, f.read().replace("\r", ""))
            if grund:
                rc, zusatz = 0, " (%s)" % grund
        print("RESULT erg %s %s%s" % (n, "ok" if rc == 0 else "FAIL %s" % {1: "output differs", 2: "no build/test files"}.get(rc, "rc=%s" % rc), zusatz), flush=True)
        ok, fail = (ok + 1, fail) if rc == 0 else (ok, fail + 1)
    print("LAST erg: %d ok, %d FAIL" % (ok, fail))
    return 1 if fail else 0


def cmd_xcc(a):
    import pipeline
    namen = a.namen or list(XCC_TEIL)
    ok = fail = 0
    for n in namen:
        var = pipeline.XCC_VARIANTE.get(n)
        base = ["bau", n, "--xcc", "--libc", "alt", "--parallel", "1"] + (["--variante", var] if var else [])
        if n in XCC_ORIGINAL:       # the unchanged source as variant neu_x (default name of the xcc variant)
            base += ["--quelle", "%s=%s" % (var or "neu_x", pfade.ort(XCC_ORIGINAL[n]))]
        b = pipeline.main(base)
        import io
        import contextlib
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            v = pipeline.main(["vergleich", n, "--ist", var or "neu_x"])
        z = pipeline.xcc_zeile(n, puffer.getvalue(), v if not b else 1)
        gleich = z[3]
        print("RESULT xcc %s %s %s" % (n, "ok" if gleich else "FAIL", "bytes %s of %s equal" % (z[1], z[2]) if z[1] is not None else "no result"), flush=True)
        ok, fail = (ok + 1, fail) if gleich else (ok, fail + 1)
    print("LAST xcc: %d ok, %d FAIL" % (ok, fail))
    return 1 if fail else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("erg", "xcc", "liste"))
    ap.add_argument("--kernel")
    ap.add_argument("--arbeit")
    ap.add_argument("--em", choices=("em256", "em1024+mapper"), help="board of the candidate kernel (default em256, UDOS boot)")
    ap.add_argument("namen", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "liste":
        import erg
        print("erg:", " ".join(erg.programme()))
        print("xcc:", " ".join(XCC_TEIL))
        return 0
    if not a.kernel or not a.arbeit:
        ap.error("--kernel and --arbeit are required")
    import gast_as
    try:
        gast_as.pruefe_hilfsmittel()
        os.makedirs(a.arbeit, exist_ok=True)
        kandidat_einsetzen(os.path.abspath(a.kernel), os.path.abspath(a.arbeit), a.em)
        return {"erg": cmd_erg, "xcc": cmd_xcc}[a.cmd](a)
    except gast_as.Fehlt as e:
        print("skip: missing", e)
        return 77


if __name__ == "__main__":
    sys.exit(main())
