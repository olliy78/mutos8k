"""Plan 60: catalog of the kernel regression tests as Python data.

One entry per test (a dict, see `test()`):
  name        unique, also the name of the result file in the guest (/tmp/<name>) and of the expected-output file
  gruppe      ALT BOOT PROC SIG PIPE MEM FS GRENZ MOUNT DEV SWAP KONS TYPEN BAU LAGE LAST (plan 60 section 3)
  stufe       1, 2 or 3 (plan 60 section 4)
  befehle     shell commands run in the guest in the current directory /mnt, one after the other
  dateien     names of files that must be on the source disk D (/mnt); resolved by kregress.bereitstellen
  rueck       result files fetched from /tmp (default: [name])
  normal      names of normalisations (kregress.NORMAL) applied before the comparison
  soll        True (default since R4): expected-output files tests/kregress/soll/<ref>/<name>.txt are required (stage 0 checks them);
              False = the test is judged by `regel` alone (regel-only test)
  regel       plausibility rule (name of a kregress.EIGENE_REGELN entry or of a gastbau.bewerten test), applied to the raw output
              in addition to the comparison with the expected output (it checks more than the comparison where the comparison is
              normalised: e.g. bootmsg, uname)
  fertig      names of prebuilt test programs (userspace/kregress/fertig/NAME.bin) the test needs
  extern      {name on /mnt: path relative to the repository} files of other projects that go onto the source disk (mode 0755)
  host        name of a host extractor (kregress.HOST): the result is made on the host from the debugger log, not fetched from /tmp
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


def test(name, gruppe, stufe, befehle, dateien=(), rueck=None, normal=(), soll=True, regel=None, fertig=(), seit="Plan 60", extern=None, host=None):
    return {"name": name, "gruppe": gruppe, "stufe": stufe, "befehle": list(befehle), "dateien": tuple(dateien),
            "rueck": list(rueck) if rueck else [name], "normal": tuple(normal), "soll": soll, "regel": regel,
            "fertig": tuple(fertig), "seit": seit, "extern": dict(extern or {}), "host": host}


def katalog():
    """-> list of test dicts in run order."""
    k = []
    # group ALT: taken over unchanged from gastbau.TESTS (b1..b11, pp, pi, pf); gastbau.bewerten is kept as plausibility rule next to the expected output (R4)
    # normalisation (plan 60 section 2.4, only what legitimately differs): ls -l time stamps of /mnt and /tmp/e1 (b1, b7), ps columns pid,
    # CPU share, cptime (b10), kernel addresses / pid / CPU usage in the pstat columns (pp, pi, pf)
    norm = {"b1": ("zeit",), "b7": ("zeit",), "b10": ("ps", "laufzeit"), "pp": ("pstat_p",), "pi": ("adressen",), "pf": ("pstat_f",)}
    for name, befehl in gastbau.TESTS:
        k.append(test(name, "ALT", 1, [befehl], dateien=ALT_DATEIEN, regel=name, normal=norm.get(name, ()), seit="Plan 47 P1 / Plan 60 R1"))
    # AP R2 (Plan 60 section 7): groups PROC, SIG, PIPE, MEM -- prebuilt programs of userspace/kregress/src, started from /mnt.
    # Rule "zeilen" (every line `name: ok`, last line `end: ok`) stays next to the expected output (R4).
    def prog(name, gruppe, prog_, extra=""):
        # extra: redirection of stderr; the info file <name>_i holds numbers that depend on the machine state (not compared)
        k.append(test(name, gruppe, 1, ["/mnt/%s >/tmp/%s %s" % (prog_, name, extra or "2>&1")], rueck=[name] + ([name + "_i"] if extra else []),
                      regel="zeilen", fertig=(prog_,), seit="Plan 60 R2"))
    prog("proc", "PROC", "kproc")
    prog("fork", "PROC", "kfork", "2>/tmp/fork_i")
    prog("sig", "SIG", "ksig")
    prog("pipe", "PIPE", "kpipe", "2>/tmp/pipe_i")
    prog("mem", "MEM", "kmem")
    # AP R3: groups FS, DEV (stage 1 part), BOOT.  Same output form and transitional rule as R2.
    prog("fs", "FS", "kfs")
    prog("fsb", "FS", "kfb")
    prog("fsa", "FS", "kfa")
    prog("dev", "DEV", "kdev", "2>/tmp/dev_i")
    prog("boot", "BOOT", "kboot", "2>/tmp/boot_i")
    # the boot screen at the login prompt (host extractor "bootschirm"): no guest command of its own (`sync` is harmless)
    k.append(test("bootmsg", "BOOT", 1, ["sync"], regel="bootmsg", host="bootschirm", normal=("uhr",), seit="Plan 60 R3"))
    # uname (V7 addition, userspace/ergaenzung/uname): the mutos-plus kernel answers with its identification string, the original
    # kernel with "not a mutos-plus kernel": a wanted difference between the references (plan 60 section 2, rule 1)
    k.append(test("uname", "BOOT", 1, ["/mnt/uname -a >/tmp/uname 2>&1"], regel="uname", seit="Plan 60 R3",
                  extern={"uname": "userspace/ergaenzung/uname/fertig/uname.bin"}))
    return k
