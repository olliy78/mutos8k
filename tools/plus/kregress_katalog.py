"""Plan 60: catalog of the kernel regression tests as Python data.

One entry per test (a dict, see `test()`):
  name        unique, also the name of the result file in the guest (/tmp/<name>) and of the expected-output file
  gruppe      ALT BOOT PROC SIG PIPE MEM FS GRENZ MOUNT DEV SWAP KONS TYPEN BAU LAGE LAST (plan 60 section 3)
  stufe       1, 2 or 3 (plan 60 section 4)
  befehle     shell commands run in the guest in the current directory /mnt, one after the other
  dateien     names of files that must be on the source disk D (/mnt); resolved by kregress.bereitstellen
  rueck       result files fetched from /tmp (default: [name])
  normal      names of normalisations (kregress.NORMAL) applied before the comparison
  soll        True when expected-output files are already required (stage 0 checks them), False while `regel` judges
  regel       transitional rule: name of a gastbau.bewerten test, used while `soll` is False
  fertig      names of prebuilt test programs (userspace/kregress/fertig/NAME.bin) the test needs
  seit        plan / work package that added the test
"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import gastbau  # noqa: E402

GRUPPEN = ("ALT", "BOOT", "PROC", "SIG", "PIPE", "MEM", "FS", "GRENZ", "MOUNT", "DEV", "SWAP", "KONS", "TYPEN", "BAU", "LAGE", "LAST")
REFERENZEN = ("original", "plus")

# files the ALT tests need on /mnt (gastbau.testdateien provides them; kernel headers come along as *.h)
ALT_DATEIEN = ("t.c", "t2.c", "prf.c", "ps", "pstat")


def test(name, gruppe, stufe, befehle, dateien=(), rueck=None, normal=(), soll=False, regel=None, fertig=(), seit="Plan 60"):
    return {"name": name, "gruppe": gruppe, "stufe": stufe, "befehle": list(befehle), "dateien": tuple(dateien),
            "rueck": list(rueck) if rueck else [name], "normal": tuple(normal), "soll": soll, "regel": regel,
            "fertig": tuple(fertig), "seit": seit}


def katalog():
    """-> list of test dicts in run order."""
    k = []
    # group ALT: taken over unchanged from gastbau.TESTS (b1..b11, pp, pi, pf); gastbau.bewerten judges until R4 records expected outputs
    for name, befehl in gastbau.TESTS:
        k.append(test(name, "ALT", 1, [befehl], dateien=ALT_DATEIEN, regel=name, seit="Plan 47 P1 / Plan 60 R1"))
    # AP R2 (Plan 60 section 7): groups PROC, SIG, PIPE, MEM -- prebuilt programs of userspace/kregress/src, started from /mnt.
    # Judged by the transitional rule "zeilen" (every line `name: ok`, last line `end: ok`) until R4 records expected outputs.
    def prog(name, gruppe, prog_, extra=""):
        # extra: redirection of stderr; the info file <name>_i holds numbers that depend on the machine state (not compared)
        k.append(test(name, gruppe, 1, ["/mnt/%s >/tmp/%s %s" % (prog_, name, extra or "2>&1")], rueck=[name] + ([name + "_i"] if extra else []),
                      regel="zeilen", fertig=(prog_,), seit="Plan 60 R2"))
    prog("proc", "PROC", "kproc")
    prog("fork", "PROC", "kfork", "2>/tmp/fork_i")
    prog("sig", "SIG", "ksig")
    prog("pipe", "PIPE", "kpipe", "2>/tmp/pipe_i")
    prog("mem", "MEM", "kmem")
    return k
