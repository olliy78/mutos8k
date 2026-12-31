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
  job         the guest session (one boot, or two: see `boot`) the test runs in: a key of JOBS.  Stage 1 tests are all in job s1 (one boot);
              stage 2 adds jobs, so stage N = all tests with stufe <= N (stage 2 contains stage 1) and the jobs run in parallel
  soll_von    name of the test whose expected-output file this test uses (stage 3: the swap test of job la has the output of the one of job sw)
  boot        1 or 2: the test runs in the first or in the second boot of its job (second boot = same disks as left by the first, plan 60 KONS)
  kern        "alle" or "plus": the test runs against every kernel / only against a mutos-plus kernel (the original cannot do it: e.g. a type 3
              root, which the loader refuses for it); plus-only tests have a Soll under `plus` only
  wechsel     commands may contain ("wechsel", NAME[, "roh"]): swap drive D to the floppy PLATTEN[NAME] (NAME 0 = the main floppy); "roh" = no
              eviction of the buffer cache before the change (shows F7 of the original kernel)
"""
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import gastbau  # noqa: E402

# the guest sessions of stage 2 (one emulator process each, up to 4 in parallel).  wurzel: disk type of the root (1: delivered 26 x 128 root, 2: delivered
# 8 x 512 root DISK-ROOT, 3: root rebuilt for 9 x 512 with the swap behind the file system); wpa: watch the mailbox (swap requests);
# kern: "plus" = the original kernel cannot do it; wanduhr: wall clock limit of one boot in seconds
JOBS = {
    # auffuellen: files without a test on /mnt, in place of the program and the two marker files of the boot tests that moved to bt: the
    # size of /mnt stays what the expected outputs of b1 and pi show
    "s1": {"wurzel": 1, "wpa": False, "kern": "alle", "wanduhr": 1500, "auffuellen": ("kboot", "pad1", "pad2")},
    "bt": {"wurzel": 1, "wpa": False, "kern": "alle", "wanduhr": 900},
    "g2": {"wurzel": 1, "wpa": False, "kern": "alle", "wanduhr": 2400},
    "sw": {"wurzel": 1, "wpa": True, "kern": "alle", "wanduhr": 2400},
    # mem: its own session, because one more program on /mnt would change the expected file and block counts of the tests of g2
    "mem": {"wurzel": 1, "wpa": False, "kern": "alle", "wanduhr": 900},
    # fp (plan 64): the floating point emulation of the mutos-plus kernel; own session (one more program on /mnt), plus kernels only
    "fp": {"wurzel": 1, "wpa": False, "kern": "plus", "wanduhr": 2400},
    # fpa (plan 64 U3): 16 groups of 2000 cases (one instruction form each) of the same program, stage 3 of the regression set; own session because of the run time
    "fpa": {"wurzel": 1, "wpa": False, "kern": "plus", "wanduhr": 5400},
    # exec (plan 68 F1): the headers the mutos-plus kernels refuse with ENOMEM; own session so the other sessions' counts stay, plus kernels only
    "exec": {"wurzel": 1, "wpa": False, "kern": "plus", "wanduhr": 900},
    "t2": {"wurzel": 2, "wpa": False, "kern": "alle", "wanduhr": 1500},
    "t3": {"wurzel": 3, "wpa": False, "kern": "plus", "wanduhr": 1500},
    "sw3": {"wurzel": 3, "wpa": True, "kern": "plus", "wanduhr": 2400},
    # stage 3 (plan 60 R6): la = the work tests and then the swap load in ONE session, the order of tests/test_plus_cpa_k65.py -- the history that
    # made F8 (wakeup) strike in plan 54d; the separate sw job has another history and did not find F8 in R7
    "la": {"wurzel": 1, "wpa": True, "kern": "alle", "wanduhr": 3000},
    # extern: no guest session of the runner but a command whose log gives the result (BAU, LAST): kregress_lauf.extern_argv / extern_ergebnis
    "bau": {"extern": True, "kern": "plus", "wanduhr": 7200},
    "ergA": {"extern": True, "kern": "plus", "wanduhr": 5400},
    "ergB": {"extern": True, "kern": "plus", "wanduhr": 5400},
    "xcc": {"extern": True, "kern": "plus", "wanduhr": 5400},
}
JOB_REIHE = ("bau", "ergA", "ergB", "xcc", "sw3", "t3", "g2", "la", "sw", "t2", "s1", "mem", "exec", "fp", "fpa", "bt")       # start order: the longest first
# stage 3 LAGE: kernel variants (gastbau.VARIANTEN) with the BSS moved by n bytes; each gets the jobs s1 (stage 1, compared with the Soll) and la
LAGE_VARIANTEN = ("pad2", "pad16", "pad64", "pad256")
LAGE_JOBS = ("s1", "bt", "la")
# the control of the method: the kernel WITHOUT the F8 fix (original wakeup) with the BSS at 8FD8H (doc/plus/gastbau.md 17) must turn red
LAGE_KONTROLLE = ("f8lage",)

# floppies that are put into drive D by ("wechsel", NAME): "fertig" = prebuilt programs, "text" = files with this content
PLATTEN = {
    "voll": {"fertig": ("kfull",)},
    "inode": {"fertig": ("kfull",)},
    # m1: for F7 (the original kernel keeps the cache blocks of an unmounted device): two identical big files that fill the data area up to block ~265,
    # where the free list of the main floppy (stale in the original kernel after the change) points; `pruefen` False: the host check skips it
    # (it is damaged on purpose in the original kernel)
    "m1": {"cmd": ("cmp", "echo"), "pruefen": False,
           "text": {"wer": "this is the floppy m1\n", "nurm1": "only on m1\n", "big": "0123456789abcdef\n" * 3750, "big2": "0123456789abcdef\n" * 3750}},
}
# programs of the cmd disk (bin/ or etc/) that tests put on D
CMD_BIN = ("dd", "cmp", "cp", "echo")
CMD_ETC = ("icheck", "dcheck")

GRUPPEN = ("ALT", "BOOT", "PROC", "SIG", "PIPE", "MEM", "FS", "GRENZ", "MOUNT", "DEV", "SWAP", "KONS", "TYPEN", "BAU", "LAGE", "LAST", "FP")
# em1024 (plan 61): the EM1024 kernel; only the outputs that differ there on purpose, the rest falls back to plus, then original
REFERENZEN = ("original", "plus", "em1024")
RUECKFALL = {"original": ("original",), "plus": ("plus", "original"), "em1024": ("em1024", "plus", "original")}

# plan 61: kernel target (gastbau.py --ziel) and guest board that belong to a reference; used by the stage 3 builds, BAU and LAST
BOARD_EM1024 = "em1024+mapper"


def ziel_fuer(referenz):
    return "em1024" if referenz == "em1024" else "em256"


# files the ALT tests need on /mnt (gastbau.testdateien provides them; kernel headers come along as *.h)
ALT_DATEIEN = ("t.c", "t2.c", "prf.c", "ps", "pstat")


# ---- plan 60 R6: deadline per command ---------------------------------------------------------------------------------------------
# A hang shows as a marker (`gscreen "END<n>"`) that never appears; with the cap of 20e9 cycles it took 25-45 min wall clock per hang (R7).  Now every
# marker gets its own cap in machine cycles (deterministic, independent of the host's load): FAKTOR x the longest run measured for that test
# (tests/kregress/fristen.json, written by `kregress.py fristen` from job.json files of healthy runs), at least FRIST_MIN; a test without a
# measurement gets FRIST_STANDARD.  The runner ends a job at the first marker whose cap runs out and reports `hang at <test>` (cpa_lauf.lauf_ueberwacht).
FRISTEN_DATEI = os.path.join(os.path.dirname(os.path.dirname(HIER)), "tests", "kregress", "fristen.json")
FRISTEN_PLATTE_DATEI = os.path.join(os.path.dirname(FRISTEN_DATEI), "fristen-platte.json")
FRIST_FAKTOR = 2
FRIST_MIN = 400_000_000         # ~35 s wall clock: tests that take less than a second of machine time still get slack
FRIST_STANDARD = 3_000_000_000


def fristen_datei(medium="diskette"):
    return FRISTEN_PLATTE_DATEI if medium == "platte" else FRISTEN_DATEI


def fristen_gemessen(medium="diskette"):
    """-> {test name: longest measured marker time in cycles} (empty without the file).  The hard disk has its own file (plan 71 T1);
    a test that is not in it yet takes the (longer) time of the diskette."""
    import json
    g = {}
    for m in ("diskette", medium):
        if os.path.isfile(fristen_datei(m)):
            g.update(json.load(open(fristen_datei(m)))["gemessen"])
    return g


def frist_fuer(name, gemessen=None):
    """Cap in cycles for every marker of test `name`."""
    g = fristen_gemessen() if gemessen is None else gemessen
    if name not in g:
        return FRIST_STANDARD
    return max(FRIST_MIN, FRIST_FAKTOR * g[name])


# plan 71 T1: the session starts with root, swap, /usr and /tmp on the GIDE hard disk (kregress_platte); /mnt and the other floppies stay.
# The other sessions test the floppy itself: g2 (media change, mount, raw devices, icheck/dcheck of the four floppies), sw (swap on the
# floppy root), t2, t3, sw3 (root disk types), bt (boot screen and unit table of a floppy start).
PLATTE_JOBS = ("s1", "um", "fair", "mm", "mem", "exec", "fp", "fpa", "la")


def medium(job, plus=True):
    """-> "platte" | "diskette" for the session `job`.  The original kernel cannot start from the hard disk (plus False);
    env MUTOS_KREGRESS_MEDIUM=diskette (kregress.py --medium) puts every session back on floppies."""
    if not plus or os.environ.get("MUTOS_KREGRESS_MEDIUM") == "diskette" or job not in PLATTE_JOBS:
        return "diskette"
    return "platte"


def test(name, gruppe, stufe, befehle, dateien=(), rueck=None, normal=(), soll=True, regel=None, fertig=(), seit="Plan 60", extern=None, host=None,
         job="s1", boot=1, soll_von=None):
    return {"name": name, "gruppe": gruppe, "stufe": stufe, "befehle": list(befehle), "dateien": tuple(dateien),
            "rueck": list(rueck) if rueck else [name], "normal": tuple(normal), "soll": soll, "regel": regel,
            "fertig": tuple(fertig), "seit": seit, "extern": dict(extern or {}), "host": host,
            "job": job, "boot": boot, "kern": JOBS[job]["kern"], "soll_von": soll_von}


def katalog():
    """-> list of test dicts in run order."""
    k = []
    # group ALT: taken over unchanged from gastbau.TESTS (b1..b11, pp, pi, pf); gastbau.bewerten is kept as plausibility rule next to the expected output (R4)
    # normalisation (plan 60 section 2.4, only what legitimately differs): ls -l time stamps of /mnt and /tmp/e1 (b1, b7), ps columns pid,
    # CPU share, cptime (b10), kernel addresses / pid / CPU usage in the pstat columns (pp, pi, pf)
    norm = {"b1": ("zeit",), "b6": ("sekunde",), "b7": ("zeit",), "b10": ("ps", "laufzeit"), "pp": ("pstat_p",), "pi": ("adressen",), "pf": ("pstat_f",)}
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
    # plan 71 T1: they check the start from a floppy (unit table, root unit 2), so they have their own floppy session bt
    k.append(test("boot", "BOOT", 1, ["/mnt/kboot >/tmp/boot 2>/tmp/boot_i"], rueck=["boot", "boot_i"], regel="zeilen", fertig=("kboot",),
                  job="bt", seit="Plan 60 R3"))
    # the boot screen at the login prompt (host extractor "bootschirm"): no guest command of its own (`sync` is harmless)
    k.append(test("bootmsg", "BOOT", 1, ["sync"], regel="bootmsg", host="bootschirm", normal=("uhr",), job="bt", seit="Plan 60 R3"))
    # uname (V7 addition, userspace/ergaenzung/uname): the mutos-plus kernel answers with its identification string, the original
    # kernel with "not a mutos-plus kernel": a wanted difference between the references (plan 60 section 2, rule 1)
    k.append(test("uname", "BOOT", 1, ["/mnt/uname -a >/tmp/uname 2>&1"], regel="uname", seit="Plan 60 R3",
                  extern={"uname": "userspace/ergaenzung/uname/fertig/uname.bin"}))
    k += stufe_p68()
    k += stufe2()
    k += stufe3()
    return k


# ---- plan 68: safety net for the rebuild of the memory management ----------------------------------------------------------------
# All programs check what a process can see from outside (contents, results, errno), not how the kernel keeps its memory.
# Own sessions: more programs on /mnt (also a change of the floppy: marker files on /mnt and /tmp) would change the file sizes and inode
# numbers that other tests expect (b1, pi).  Job um: the one test of stage 1, side by side with s1; job mm: stage 2.
JOBS["um"] = {"wurzel": 1, "wpa": False, "kern": "alle", "wanduhr": 1500}
JOBS["mm"] = {"wurzel": 1, "wpa": False, "kern": "alle", "wanduhr": 2400}
# fair (plan 71 S1): 8 computing processes, all get the processor; plus kernels only (the original starves some, as V7 does)
JOBS["fair"] = {"wurzel": 1, "wpa": False, "kern": "plus", "wanduhr": 900}
JOB_REIHE = JOB_REIHE + ("mm", "um", "fair")


def stufe_p68():
    k = [test("umem", "MEM", 1, ["/mnt/kumem >/tmp/umem 2>&1"], fertig=("kumem",), regel="zeilen", job="um", seit="Plan 68"),
         test("fair", "PROC", 1, ["/mnt/kfair >/tmp/fair 2>/tmp/fair_i"], fertig=("kfair",), rueck=["fair", "fair_i"], regel="zeilen", job="fair", seit="Plan 71")]
    for name, gruppe, progs in (("sleep", "PROC", ("ksleep",)), ("grow", "MEM", ("kgrow",)), ("args", "PROC", ("kargs", "kxs")),
                                ("badptr", "MEM", ("kbad",)), ("ptrace", "PROC", ("kpt",)), ("corefile", "SIG", ("kcore",)),
                                ("phys", "DEV", ("kphys",))):
        # badptr: outcome lines, they differ between kernels on purpose: the expected output alone judges them
        # times_gap stays r=0 on every kernel: the libc stub times.s does not evaluate the error of the system call
        k.append(test(name, gruppe, 2, ["/mnt/%s >/tmp/%s 2>&1" % (progs[0], name)], fertig=progs,
                      regel=None if name == "badptr" else "zeilen", job="mm", seit="Plan 68"))
    k.append(test("kh_mm", "KONS", 2, [], host="diskcheck", regel="diskcheck", job="mm", seit="Plan 68"))
    return k


# ---- AP R5: stage 2 --------------------------------------------------------------------------------------------------------

CHECKS = ("icheck", "dcheck")


def kons_befehle(pfx):
    """KONS, first boot: files on every writable file system, sync, then icheck/dcheck of the cmd disk on the raw device of each of the four
    file systems (a file system is checked right after a `sync` and only written to afterwards, so the check sees it quiet: the results of
    the check of /tmp go to /mnt, all others to /tmp).  Every command stays below the 256 characters of a tty line."""
    k = "/tmp/" + pfx + "kons1"
    return ["cat /mnt/dcheck >/tmp/ksave; cat /mnt/dcheck >/mnt/ksave; cat /etc/ttys /etc/passwd /etc/motd >/ksave",
            "sync; /mnt/icheck /dev/rrk0 >/mnt/ki0 2>&1; /mnt/dcheck /dev/rrk0 >/mnt/kd0 2>&1",
            "sync; /mnt/icheck /dev/rrk1 >/tmp/ki1 2>&1; /mnt/dcheck /dev/rrk1 >/tmp/kd1 2>&1",
            "sync; /mnt/icheck /dev/rrk2 >/tmp/ki2 2>&1; /mnt/dcheck /dev/rrk2 >/tmp/kd2 2>&1",
            "sync; /mnt/icheck /dev/rrk3 >/tmp/ki3 2>&1; /mnt/dcheck /dev/rrk3 >/tmp/kd3 2>&1",
            "cat /mnt/ki0 /mnt/kd0 /tmp/ki1 /tmp/kd1 /tmp/ki2 /tmp/kd2 /tmp/ki3 /tmp/kd3 >" + k]


def kons2_befehle(pfx):
    """KONS, second boot (same floppies as the first boot left them): the files are still there and equal; the four file systems check clean again."""
    k = "/tmp/" + pfx + "kons2"
    return ["(cmp /mnt/ksave /tmp/ksave && echo ksave_tmp: ok || echo ksave_tmp: FAIL) >" + k + " 2>&1",
            "(cmp /mnt/ksave /mnt/dcheck && echo ksave_mnt: ok || echo ksave_mnt: FAIL) >>" + k + " 2>&1",
            "cat /etc/ttys /etc/passwd /etc/motd >/tmp/kref; (cmp /tmp/kref /ksave && echo ksave_root: ok || echo ksave_root: FAIL) >>" + k + " 2>&1",
            "(ls -l /ksave /tmp/ksave /mnt/ksave) >>" + k + " 2>&1",
            "sync; /mnt/icheck /dev/rrk0 >/mnt/ki0 2>&1; /mnt/dcheck /dev/rrk0 >/mnt/kd0 2>&1",
            "sync; /mnt/icheck /dev/rrk1 >/tmp/ki1 2>&1; /mnt/dcheck /dev/rrk1 >/tmp/kd1 2>&1",
            "sync; /mnt/icheck /dev/rrk2 >/tmp/ki2 2>&1; /mnt/dcheck /dev/rrk2 >/tmp/kd2 2>&1",
            "sync; /mnt/icheck /dev/rrk3 >/tmp/ki3 2>&1; /mnt/dcheck /dev/rrk3 >/tmp/kd3 2>&1",
            "cat /mnt/ki0 /mnt/kd0 /tmp/ki1 /tmp/kd1 /tmp/ki2 /tmp/kd2 /tmp/ki3 /tmp/kd3 >>" + k]


def stufe2():
    """AP R5 (plan 60 section 7): GRENZ, MOUNT, DEV (raw), KONS, TYPEN, SWAP."""
    k = []
    cmds = ("icheck", "dcheck", "echo", "cmp")
    # -- job g2: the table limits, mount, raw devices, consistency (type 1 root)
    k.append(test("gr", "GRENZ", 2, ["/mnt/kgr >/tmp/gr 2>/tmp/gr_i"], fertig=("kgr",), rueck=["gr", "gr_i"], regel="zeilen", job="g2", seit="Plan 60 R5"))
    for n, a in (("grspace", "space"), ("grinode", "inode")):
        k.append(test(n, "GRENZ", 2, [("wechsel", "voll" if a == "space" else "inode"), "/mnt/kfull %s >/tmp/%s 2>/tmp/%s_i" % (a, n, n), ("wechsel", 0)],
                      rueck=[n, n + "_i"], regel="zeilen", job="g2", seit="Plan 60 R5"))
    k.append(test("mount", "MOUNT", 2, ["/mnt/cp /mnt/kmount /tmp/kmount", "cd /; /tmp/kmount >/tmp/mount 2>/tmp/mount_i; cd /mnt"],
                  fertig=("kmount",), dateien=("cp",), rueck=["mount", "mount_i"], regel="zeilen", job="g2", seit="Plan 60 R5"))
    # F7: change to m1 without cache eviction, read, write a file, compare the two big files (the programs come from m1: the main floppy is gone)
    k.append(test("mntf7", "MOUNT", 2, [("wechsel", "m1", "roh"), "(ls /mnt; cat /mnt/wer) >/tmp/mntf7 2>&1", "cat /mnt/nurm1 >/mnt/neu 2>>/tmp/mntf7",
                                        "(/mnt/cmp /mnt/big /mnt/big2 && /mnt/echo big_equal || /mnt/echo big_DIFFERENT; cat /mnt/neu) >>/tmp/mntf7 2>&1",
                                        ("wechsel", 0)], job="g2", seit="Plan 60 R5"))
    k.append(test("raw", "DEV", 2, ["/mnt/kraw >/tmp/raw 2>/tmp/raw_i"], fertig=("kraw",), dateien=("dd", "cmp"), rueck=["raw", "raw_i"], regel="zeilen", job="g2",
                  seit="Plan 60 R5"))
    # Plan 53 B1b (fault F5): the heap against the stack; the original kernel destroys the child ("accepted"/"destroyed"), mutos-plus answers ENOMEM
    k.append(test("brk", "MEM", 2, ["/mnt/kbrk >/tmp/brk 2>&1"], fertig=("kbrk",), job="mem", seit="Plan 53 B1b"))
    # Plan 64 U2: floating point emulation (kfq.c + kfq1.s; expected output computed by tools/plus/fptest.py from the model, tests/kregress/soll/plus/fp.txt)
    k.append(test("fp", "FP", 2, ["/mnt/kfq >/tmp/fp 2>&1"], fertig=("kfq",), job="fp", seit="Plan 64 U2"))
    # Plan 68 F1: an E811 program (cc -i) is refused with ENOMEM, the shell says "too big" (before: ENOEXEC, read as a script); E807 is the control
    k.append(test("exec", "MEM", 2, ["cd /tmp; cc -o x7 /mnt/t2.c >exec 2>&1; cc -i -o x11 /mnt/t2.c >>exec 2>&1; cd /mnt",
                                      "cd /tmp; ./x7 >>exec 2>&1; sh -c ./x11 >>exec 2>&1; /mnt/echo x11 $? >>exec; cd /mnt"],
                  dateien=("t2.c", "echo"), job="exec", seit="Plan 68 F1"))
    k.append(test("kons1", "KONS", 2, kons_befehle(""), dateien=cmds, job="g2", seit="Plan 60 R5", normal=("zeit",), regel="kons"))
    k.append(test("kons2", "KONS", 2, kons2_befehle(""), dateien=cmds, job="g2", boot=2, seit="Plan 60 R5", normal=("zeit",), regel="kons"))
    # -- host check of all floppy images of a job after its last boot (the independent counterpart of icheck/dcheck: k1520disktool check --full)
    for j in ("s1", "g2", "sw", "t2", "t3", "sw3", "mem", "bt"):
        k.append(test("kh_" + j, "KONS", 2, [], host="diskcheck", regel="diskcheck", soll=True, job=j, seit="Plan 60 R5"))
    # -- job sw / sw3: the swap load of tests/test_plus_cpa_k65.py (tools/plus/swap_last.py), type 1 and type 3 root
    for j, p, nk in (("sw", "", 4), ("sw3", "3", 8)):      # children: 4 on the 244 swap blocks of type 1 (as test_plus_cpa_k65 format0; 8 children halt the machine there), 8 on type 3
        sc = [("cc -o /tmp/swv swv.c >/tmp/cc1.log 2>&1"), "/tmp/swv >/tmp/swv.out", "cc -o /tmp/swl swl.c >/tmp/cc2.log 2>&1", "/tmp/swl %d >/tmp/swl.log 2>&1" % nk,
              "(cat prf.c | cat | cat | cat | cat >/tmp/pip && cmp prf.c /tmp/pip && ls -l /tmp/pip) >/tmp/pipok 2>&1",
              "(cat /tmp/cc1.log /tmp/swv.out /tmp/cc2.log /tmp/swl.log /tmp/pipok) >/tmp/swap%s 2>&1" % p]
        k.append(test("swap" + p, "SWAP", 2, sc, dateien=("swl.c", "swv.c", "prf.c", "ps", "pstat", "cmp", "echo"), normal=("zeit",), job=j, seit="Plan 60 R5",
                      ))
        k.append(test("swapps" + p, "SWAP", 2, ["(cat /tmp/psl; echo ==; cat /tmp/pstl) >/tmp/swapps%s 2>&1" % p], soll=False, regel="swapps", job=j, seit="Plan 60 R5"))
        k.append(test("swapreq" + p, "SWAP", 2, [], host="swapreq", regel="zeilen", job=j, seit="Plan 60 R5"))
    # -- jobs t2, t3: root of disk type 2 / 3: BOOT + FS + KONS subset
    for j, p in (("t2", "t2"), ("t3", "t3")):
        for n, prog, extra in (("boot", "kboot", "2>/tmp/%sboot_i"), ("fs", "kfs", "2>&1"), ("fsb", "kfb", "2>&1"), ("fsa", "kfa", "2>&1")):
            e = extra % p if "%s" in extra else extra
            k.append(test(p + n, "TYPEN", 2, ["/mnt/%s >/tmp/%s%s %s" % (prog, p, n, e)], fertig=(prog,), regel="zeilen", job=j, seit="Plan 60 R5",
                          rueck=[p + n] + ([p + n + "_i"] if n == "boot" else [])))
        k.append(test(p + "msg", "TYPEN", 2, ["sync"], regel="bootmsg", host="bootschirm", normal=("uhr",), job=j, seit="Plan 60 R5"))
        k.append(test(p + "kons1", "TYPEN", 2, kons_befehle(p), dateien=cmds, job=j, seit="Plan 60 R5", normal=("zeit",), regel="kons_t2" if j == "t2" else "kons"))
        k.append(test(p + "kons2", "TYPEN", 2, kons2_befehle(p), dateien=cmds, job=j, boot=2, seit="Plan 60 R5", normal=("zeit",), regel="kons_t2" if j == "t2" else "kons"))
    return k


# ---- AP R6: stage 3 ---------------------------------------------------------------------------------------------------------------

# LAST tests the kernel, not the programs: of the about 100 programs of userspace/ergaenzung only those that use different parts of it
# (project owner 2026-12-30).  All of them: tests/test_erg.py, when a program, the libc or the compiler changes.
ERG_AUSWAHL = {
    "at": "chmod, popen, spool directory", "atrun": "set-uid, setgid/setuid, exec", "awk": "big program, sbrk, floating point",
    "cron": "background, wait, signals", "cu": "serial line, alarm, pause, kill, ioctl", "dump": "raw disk in big transfers",
    "find": "chdir through the tree, fork/exec", "format": "ioctl of the disk driver", "fsck": "raw file system, sbrk, sync",
    "gkermit": "serial line, stty, alarm with longjmp", "kstat": "export table, /dev/kmem", "lpd": "daemon, link, spool", "lpr": "set-uid, link, unlink",
    "mail": "lock files, chown, umask, system", "newgrp": "setgid/setuid, exec", "nice": "priority", "restor": "raw disk written, chown",
    "sort": "memory and temporary files", "time": "times", "vmake": "many processes, file times",
}
ERG_JOBS = ("ergA", "ergB")


def erg_teilung(namen):
    """The programs of ERG_AUSWAHL split over ERG_JOBS (erg tests are independent single boots of 1 to 5 minutes each)."""
    namen = [n for n in namen if n in ERG_AUSWAHL]
    return {j: namen[i::len(ERG_JOBS)] for i, j in enumerate(ERG_JOBS)}


def stufe3():
    import fptest
    fpa = [test("fa_" + n, "FP", 3, ["/mnt/kfq g %d %d %d >/tmp/fa_%s 2>&1" % (kd, sb, fptest.N_GRUPPE, n)], fertig=("kfq",), job="fpa", seit="Plan 64 U3")
           for n, kd, sb in fptest.GRUPPEN]
    return fpa + stufe3_rest()


def stufe3_rest():
    """AP R6: BAU, LAGE, LAST.  LAGE: the job la (also run for every kernel variant); BAU/LAST: extern jobs (command + result text from its log)."""
    k = []
    # -- job la: ALT work tests (judged by their rule only: /mnt carries more files here, b1 would differ from the Soll) + the swap load of sw
    la_dateien = ALT_DATEIEN + ("swl.c", "swv.c", "cmp", "echo")
    for name, befehl in gastbau.TESTS:
        n = "la_" + name
        k.append(test(n, "LAGE", 3, [re.sub(r"/tmp/%s\b" % name, "/tmp/" + n, befehl)], dateien=la_dateien, soll=False, regel=name, job="la",
                      seit="Plan 60 R6"))
    sc = ["cc -o /tmp/swv swv.c >/tmp/cc1.log 2>&1", "/tmp/swv >/tmp/swv.out", "cc -o /tmp/swl swl.c >/tmp/cc2.log 2>&1", "/tmp/swl 4 >/tmp/swl.log 2>&1",
          "(cat prf.c | cat | cat | cat | cat >/tmp/pip && cmp prf.c /tmp/pip && ls -l /tmp/pip) >/tmp/pipok 2>&1",
          "(cat /tmp/cc1.log /tmp/swv.out /tmp/cc2.log /tmp/swl.log /tmp/pipok) >/tmp/la_swap 2>&1"]
    k.append(test("la_swap", "LAGE", 3, sc, dateien=la_dateien, normal=("zeit",), job="la", soll_von="swap", seit="Plan 60 R6"))
    k.append(test("la_swapps", "LAGE", 3, ["(cat /tmp/psl; echo ==; cat /tmp/pstl) >/tmp/la_swapps 2>&1"], soll=False, regel="swapps", job="la", seit="Plan 60 R6"))
    k.append(test("la_swapreq", "LAGE", 3, [], host="swapreq", regel="zeilen", job="la", soll_von="swapreq", seit="Plan 60 R6"))
    # -- BAU / LAST: one result text each, made by the host extractor `extern` from the log of the command
    k.append(test("bau_fix", "BAU", 3, [], host="extern", soll=False, regel="bau", job="bau", seit="Plan 60 R6"))
    for j in ERG_JOBS:
        k.append(test("last_erg" + j[-1].lower(), "LAST", 3, [], host="extern", soll=False, regel="last", job=j, seit="Plan 60 R6"))
    k.append(test("last_xcc", "LAST", 3, [], host="extern", soll=False, regel="last", job="xcc", seit="Plan 60 R6"))
    return k
