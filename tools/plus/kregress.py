#!/usr/bin/env python3
"""Plan 60: kernel regression runner (branch mutos-plus).

  kregress.py lauf   --stufe N --kernel original|FILE [--referenz original|plus] --arbeit DIR [--nur GRUPPE,...] [--json F]
  kregress.py soll   --kernel original|FILE --referenz original|plus --arbeit DIR [--nur GRUPPE,...] [--stufe N]
  kregress.py bauen  [NAME ...] [--neu]  build the prebuilt test programs (userspace/kregress/src) in the guest into fertig/
  kregress.py stufe0                     host checks of the catalog (no guest)
  kregress.py job    --job J ...         (internal) one guest session of `lauf`/`soll`, see kregress_lauf.py

Stage N = all tests up to stage N (stage 2 contains stage 1).  The tests are grouped into jobs (catalog JOBS): stage 1 is the single job s1 (one
boot); stage 2 adds jobs for the table limits/mount/raw devices/consistency (g2), the swap load (sw, sw3) and the root types 2 and 3 (t2, t3), which
run side by side (at most 4 emulator processes).  Tests that the original kernel cannot do (kern "plus": a type 3 root) are skipped for it.

`lauf` boots the kernel over CP/A (cpa_lauf), runs the commands of the tests of a job in ONE guest session (a second boot from the same floppies
where the tests say so), fetches the result files from /tmp, normalises them (section 2.4 of the plan) and compares them with the expected output
tests/kregress/soll/<referenz>/<name>.txt.  Tests without expected output (catalog field soll False) are judged by their rule alone; the rule of the others
(plausibility) is applied in addition to the comparison.  Report: text on stdout, JSON in <arbeit>/kregress.json (or --json).
Exit 0 = all equal, 1 = deviation, 77 = emulator / tool chain missing.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import kregress_katalog as kat  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
SOLL_DIR = os.path.join(WURZEL, "tests", "kregress", "soll")
FERTIG_DIR = pfade.ort("userspace", "kregress", "fertig")
SRC_DIR = pfade.ort("userspace", "kregress", "src")
SKIP = 77
WANDUHR = 3600          # wall-clock limit of one guest run (s)
# plan 71 C4: expected outputs that differ only on the 4 MB card (--em em1024+mapper+4m, the memory line of the boot screen)
SOLL_4M = "em1024-4m"


# ---- normalisation (plan 60 section 2.4): mask only what legitimately differs between runs --------------------------------

def _zeit(t):
    t = re.sub(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun) [A-Z][a-z]{2} [ 0-9]\d \d\d:\d\d:\d\d( [A-Z]{3,4})? \d{4}\b", "<DATE>", t)
    t = re.sub(r"\b[A-Z][a-z]{2} [ 0-9]\d (\d\d:\d\d|\d{4})\b", "<MTIME>", t)          # ls -l time stamps
    return t


def _sekunde(t):
    """Last digit of the seconds of a `date` line: a kernel that starts 0.3 s later may be on the other side of the second (plan 68 M7c)."""
    return re.sub(r"\b(\d\d:\d\d:\d)\d\b", r"\1<S>", t)


def _tageszeit(t):
    """plan 70 P1, only for runs whose U8001 does not have 4 MHz: the guest time at which a `date` line is printed depends on the work done before,
    which takes less time on a faster CPU (measured 8 MHz: 5..10 s earlier): the whole time of day is masked (input: after `_sekunde`)."""
    return re.sub(r"\b\d\d:\d\d:\d<S>", "<TIME>", t)


def _anderer_takt():
    """True when MUTOS_EMOPT sets a U8001 clock other than 4 MHz."""
    m = re.findall(r"--em-mhz[ =](\d+)", os.environ.get("MUTOS_EMOPT", ""))
    return bool(m) and m[-1] != "4"


def _adressen(t):
    """Kernel addresses (4 hex digits, upper case) at the start of a line (pstat -p/-i/-f)."""
    return re.sub(r"(?m)^([0-9A-F]{4})(?=\s)", "<ADR>", t)


def _laufzeit(t):
    """ps TIME column (m:ss)."""
    return re.sub(r"\b\d+:\d\d\b", "<TIME>", t)


def _uhr(t):
    """Clock line of the CP/A screen (`HH:MM:SS` alone on a line, top right): the host's wall clock at the time of the run."""
    return re.sub(r"(?m)^\s*\d\d:\d\d:\d\d\s*$", "<CLOCK>", t)


def _spalten(t, kopf, n, aktion):
    """Apply `aktion(felder)` (in place) to the data lines of a pstat table: lines that follow the header line starting with
    `kopf` and have exactly `n` whitespace-separated fields.  The line is rebuilt with single blanks (only normalised text)."""
    aus, dabei = [], False
    for z in t.split("\n"):
        f = z.split()
        if z.lstrip().startswith(kopf):
            dabei = True
        elif dabei and len(f) == n:
            aktion(f)
            z = " ".join(f)
        aus.append(z)
    return "\n".join(aus)


def _ps(t):
    """`ps` (b10): the pid column (right-aligned in columns 14..16; the number of earlier processes shifts it; pid 0, 1, 2 =
    scheduler, init, console shell are fixed and stay) and the CPU
    percentage `NN%` (time share).  The cptime column is masked by `laufzeit`."""
    t = re.sub(r"(?m)^(?!tty|---)(.{14})(?!  [012]\b)[ \d]{3}(?= )", r"\1<P>", t)
    return re.sub(r"\b\d+%", "<CPU>", t)


def _pstat_p_zeit(t):
    """`pstat -p`: the TI column is `p_time`, the seconds a process has been in core (clock.c counts it once a second and stops at 127 = 7F).  A process
    that lives long enough shows the saturated 7F (fixed, stays visible); a young one (the `pstat` process itself) shows a value that depends on the
    timing of the run (measured plan 65 L1 / plan 62 O4: 0xC in the reference, 0xD in other runs) and is masked.  Applied to the actual output
    and to the expected output, so the reference file is not re-recorded."""
    def a(f):
        if f[6] != "7F":
            f[6] = "<TI>"
    return _spalten(t, "LOC S", 18, a)


def _pstat_p(t):
    """`pstat -p` (pp): per process the table address LOC, the pid PI (not 0, 1, 2), the CPU usage CP (time) and the kernel addresses in WCH,
    LINK and TEXT when they are not 0 (0 = no wait channel / not linked / no text: that stays visible).  TI: see _pstat_p_zeit."""
    def a(f):
        f[0], f[7] = "<ADR>", "<CP>"
        if f[6] != "7F":
            f[6] = "<TI>"
        if f[10] not in ("0", "1", "2"):           # pid 0, 1, 2: scheduler, init, console shell (fixed)
            f[10] = "<PID>"
        for i in (14, 15, 16):
            if f[i] != "0":
                f[i] = "<ADR>"
    return _spalten(t, "LOC S", 18, a)


def _pstat_f(t):
    """`pstat -f` (pf): file table address LOC, inode address INOD, and an OFFS that is only a stale kernel pointer (it
    equals the LOC of another line: the console entry has no offset)."""
    locs = {z.split()[0] for z in t.split("\n") if len(z.split()) == 5 and re.fullmatch(r"[0-9A-F]{4}", z.split()[0])}

    def a(f):
        if f[4] in locs:
            f[4] = "<ADR>"
        f[0], f[3] = "<ADR>", "<ADR>"
    return _spalten(t, "LOC FLG", 5, a)


def _pstat_p_lage(t):
    """Only for the kernels of the group LAGE (BSS moved): in `pstat -p` the columns TI (tty pointer, low byte) and LINK (next process in a sleep chain) are
    derived from kernel ADDRESSES (which hash chain a sleep channel falls into, which tty structure sits where), so moving the BSS changes them
    without any fault (measured plan 60 R6: pad16 LINK of init, pad64/pad256 TI of the pstat process).  Masked in addition to `pstat_p`."""
    def a(f):
        f[6], f[15] = "<ADR>", "<ADR>"
    return _spalten(t, "LOC S", 18, a)


NORMAL = {"zeit": _zeit, "sekunde": _sekunde, "adressen": _adressen, "laufzeit": _laufzeit, "uhr": _uhr, "ps": _ps, "pstat_p": _pstat_p, "pstat_f": _pstat_f}


def platte_angleichen(name, text):
    """Plan 71 T1: what a session on the hard disk shows differently for reasons of the medium, mapped to the diskette form.  Applied to
    the normalised actual output; where a column is only masked also to the expected output (both directions give the same text).
      b5 b9   the file times: the guest clock runs with the emulated time and less of it passes waiting for the disk
      b6      likewise the time of day of `date`
      b10     whether `ps` shows a CPU share for a process, and the width of the columns before it: depends on the time spent
      pi      the root is unit 4 (not 2) and /tmp unit 6 (not 0); /usr holds two device nodes more (64 bytes instead of 32); the order
              of the in-core inode table depends on the order of the mounts
      la_swap the swap area of a hard disk root (rk.c swapcfg: 13952, 2048 blocks) instead of the one of the floppy
    Anything else must be equal."""
    if name in ("b5", "b9"):
        return _zeit(text)
    if name == "b6":
        return _tageszeit(_sekunde(text))
    if name == "b10":
        return re.sub(r" +", " ", text.replace("<CPU>", ""))
    if name == "pi":
        aus = []
        for z in text.split("\n"):
            m = re.match(r"(<ADR>[ A-Z]+\d+  )(4,  [0-9])(.*)$", z)
            if m:
                z = m.group(1) + {"4,  4": "4,  2", "4,  6": "4,  0"}.get(m.group(2), m.group(2)) + m.group(3)
                if "M" in m.group(1)[5:]:
                    z = re.sub(r" +\d+$", " <SIZE>", z)
            aus.append(z)
        return "\n".join(aus[:2] + sorted(x for x in aus[2:] if x) + [""])
    if name == "la_swap":
        return text.replace("swplo=13951 nswap=2048", "swplo=249 nswap=244")
    return text


def normalisieren(test, text, lage=False):
    """Normalise one result text: CR removed, trailing blanks stripped, empty lines dropped, then the masks of the test."""
    t = text.replace("\r", "")
    t = "\n".join(z.rstrip() for z in t.split("\n") if z.strip())
    for n in test["normal"]:
        t = NORMAL[n](t)
        if lage and n == "pstat_p":
            t = _pstat_p_lage(t)
    return t + "\n" if t else ""


# ---- stage 0: host only -------------------------------------------------------------------------------------------------

def soll_pfad(referenz, name, wurzel=None):
    return os.path.join(wurzel or SOLL_DIR, referenz, name + ".txt")


def quelle_sha(pfad):
    return hashlib.sha256(open(pfad, "rb").read()).hexdigest()


# test programs (userspace/kregress/src/NAME.c) that need further source files (assembler stubs) in the build
EXTRA = {"kproc": ["kgetppid.s"], "kfq": ["kfq1.s"]}


def quellhash(name):
    """Hash of every input of the build of NAME: src/NAME.c alone (plain sha256) or, with extra files, sha256 over
    name, length and bytes of the .c file and the extra files in link order."""
    c = os.path.join(SRC_DIR, name + ".c")
    if name not in EXTRA:
        return quelle_sha(c)
    h = hashlib.sha256()
    for f in [name + ".c"] + EXTRA[name]:
        b = open(os.path.join(SRC_DIR, f), "rb").read()
        h.update(f.encode() + b"\0" + str(len(b)).encode() + b"\0" + b)
    return h.hexdigest()


BAU_FEHLER = ("Undefined:", "internal error", "cannot open", "Fatal error", "Can't find", "error exit", "multiply defined")


def bau_fehler(text):
    """Messages of cc/as/ld that mean the program is NOT usable although a binary file exists (ld writes one with undefined symbols).
    -> the first matching marker or None."""
    for m in BAU_FEHLER:
        if m in (text or ""):
            return m
    return None


def zeilen_regel(text):
    """Transitional rule of the R2 programs (until R4 records expected outputs): every line is `name: ok`, and the
    last one is `end: ok` (the program ran to its end).  -> list of messages (empty = fine)."""
    z = [x.rstrip() for x in text.replace("\r", "").split("\n") if x.strip()]
    m = ["%s" % x for x in z if not re.fullmatch(r"[a-z0-9_]+: ok", x)]
    if not z or z[-1] != "end: ok":
        m.append("program did not run to its end (no final 'end: ok')")
    return m


def bootmsg_regel(text):
    """Transitional rule of the BOOT screen (the screen at the login prompt): the M8KBOOT control mask with the unit -> drive
    assignment, the kernel's `mem = N` line (the kernel got to startup()), and the `single user login:` prompt (init and the
    console are up).  Everything else (clock, texts) is compared only once expected outputs exist (R4)."""
    m = []
    for rx, what in ((r"remove mutos8000 boot - disk", "loader text 'remove mutos8000 boot - disk'"),
                     (r"insert mutos8000 root - disk on rk2", "root disk on rk2 (root unit = 2)"),
                     (r"floppy - drive\.+:\s+0\s+1\s+2\s+3", "drive row 0 1 2 3"),
                     (r"mutos\s+- rk\.+:\s+0\s+1\s+2\s+3", "unit row 0 1 2 3 (M8KCFG table: unit k on drive k)"),
                     (r"(?m)^mem = \d+", "kernel line 'mem = N'"),
                     (r"single user login:", "prompt 'single user login:' on the screen"),
                     (r"(?m)^login_in_time: ok$", "prompt within the limit (login_in_time: ok)")):
        if not re.search(rx, text):
            m.append("boot screen lacks " + what)
    return m


def uname_regel(text):
    """`uname -a`: the mutos-plus kernel prints its identification string, the original kernel reports that it is none (a wanted
    difference between the references, plan 60 section 2 rule 1).  Anything else is a failure."""
    z = [x.strip() for x in text.replace("\r", "").split("\n") if x.strip()]
    if len(z) == 1 and (z[0] == "uname: not a mutos-plus kernel" or re.fullmatch(r"MUTOS-PLUS \d+\.\d+ \d", z[0])):
        return []
    return ["unexpected uname output: %r" % z]


EIGENE_REGELN = {"zeilen": zeilen_regel, "bootmsg": bootmsg_regel, "uname": uname_regel}


def stufe0(katalog=None):
    """Consistency checks of the catalog.  -> list of failures (empty = ok)."""
    k = kat.katalog() if katalog is None else katalog
    f = []
    namen = [t["name"] for t in k]
    for n in sorted({n for n in namen if namen.count(n) > 1}):
        f.append("name %s occurs %d times" % (n, namen.count(n)))
    rueck = {}
    for t in k:
        n = t["name"]
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,13}", n):
            f.append("%s: name must match [a-z][a-z0-9_]{0,13} (guest file name in /tmp)" % n)
        if t["gruppe"] not in kat.GRUPPEN:
            f.append("%s: unknown group %s" % (n, t["gruppe"]))
        if t["stufe"] not in (1, 2, 3):
            f.append("%s: stage %r not in 1..3" % (n, t["stufe"]))
        if (not t["befehle"] and not t["host"]) or not all(isinstance(b, (str, tuple)) for b in t["befehle"]):
            f.append("%s: no commands" % n)
        if t["job"] not in kat.JOBS:
            f.append("%s: unknown job %s" % (n, t["job"]))
        elif t["kern"] != kat.JOBS[t["job"]]["kern"]:
            f.append("%s: kern %s differs from the job's" % (n, t["kern"]))
        if t["boot"] not in (1, 2):
            f.append("%s: boot %r not in 1..2" % (n, t["boot"]))
        for b in t["befehle"]:
            if isinstance(b, tuple) and (b[0] != "wechsel" or not (b[1] == 0 or b[1] in kat.PLATTEN) or len(b) > 3 or (len(b) == 3 and b[2] != "roh")):
                f.append("%s: bad command %r" % (n, b))
            if isinstance(b, str) and len(b) > 200:
                f.append("%s: command longer than 200 characters (tty line limit 256): %s" % (n, b[:40]))
        if t["boot"] == 2 and any(isinstance(b, tuple) for b in t["befehle"]):
            f.append("%s: no floppy change in the second boot" % n)
        if n not in t["rueck"]:
            f.append("%s: result file %s not among rueck" % (n, n))
        for r in t["rueck"]:
            if rueck.setdefault(r, n) != n:
                f.append("%s: result file %s also produced by %s" % (n, r, rueck[r]))
        for x in t["normal"]:
            if x not in NORMAL:
                f.append("%s: unknown normalisation %s" % (n, x))
        if not t["soll"] and not t["regel"]:
            f.append("%s: neither expected output (soll) nor transitional rule (regel)" % n)
        if t["regel"] and t["regel"] not in EIGENE_REGELN:
            import gastbau
            if t["regel"] not in [x for x, _ in gastbau.TESTS]:
                f.append("%s: regel %s is not a gastbau test" % (n, t["regel"]))
        if t["soll"]:
            sn = t["soll_von"] or n
            p = soll_pfad("original" if t["kern"] == "alle" else "plus", sn)         # plus-only tests have a Soll under `plus` only
            if t["kern"] == "plus" and os.path.isfile(soll_pfad("original", sn)):
                f.append("%s: plus-only test must not have a Soll under original" % n)
            if not os.path.isfile(p):
                f.append("%s: expected output missing: %s" % (n, os.path.relpath(p, WURZEL)))
        for pf, rel in t["extern"].items():
            if not os.path.isfile(pfade.ort(rel)):
                f.append("%s: extern file %s missing (%s)" % (n, pf, rel))
        if t["host"] and t["host"] not in HOST:
            f.append("%s: unknown host extractor %s" % (n, t["host"]))
        for pf in t["fertig"] + tuple(x for pn in kat.PLATTEN for x in kat.PLATTEN[pn].get("fertig", ())):
            b, q, s = (os.path.join(FERTIG_DIR, pf + e) for e in (".bin", ".quelle", ""))
            c = os.path.join(SRC_DIR, pf + ".c")
            if not (os.path.isfile(b) and os.path.isfile(q) and os.path.isfile(c)):
                f.append("%s: prebuilt program %s incomplete (need src/%s.c, fertig/%s.bin, fertig/%s.quelle)" % (n, pf, pf, pf, pf))
            elif quellhash(pf) != open(q).read().split("\n")[0].strip():
                f.append("%s: fertig/%s.quelle does not match src/%s.c (sha256)" % (n, pf, pf))
    # R6: soll_von names a test with an expected output; fristen.json names tests of the catalog
    for t in k:
        if t["soll_von"] and t["soll_von"] not in namen:
            f.append("%s: soll_von %s is no test" % (t["name"], t["soll_von"]))
    for n in kat.fristen_gemessen("platte"):
        if n not in namen:
            f.append("fristen.json / fristen-platte.json: %s is no test of the catalog" % n)
    # expected-output files without a catalog entry
    if os.path.isdir(SOLL_DIR):
        for ref in sorted(os.listdir(SOLL_DIR)):
            if ref not in kat.REFERENZEN + (SOLL_4M,):
                f.append("soll/%s: unknown reference" % ref)
                continue
            for fn in sorted(os.listdir(os.path.join(SOLL_DIR, ref))):
                if fn.endswith(".txt") and fn[:-4] not in namen:
                    f.append("soll/%s/%s: no test of that name in the catalog" % (ref, fn))
    return f


# ---- guest run ------------------------------------------------------------------------------------------------------------

def auswaehlen(stufe, nur=None, kernel=None, jobs=None):
    """Tests of stage <= `stufe` (stage 2 contains stage 1), of the groups `nur`; for the original kernel without the plus-only tests."""
    k = [t for t in kat.katalog() if t["stufe"] <= stufe]
    if kernel == "original":
        k = [t for t in k if t["kern"] == "alle"]
    if jobs:
        k = [t for t in k if t["job"] in {x.strip() for x in jobs.split(",")}]
    if nur:
        g = {x.strip().upper() for x in nur.split(",")}
        unbekannt = g - set(kat.GRUPPEN)
        if unbekannt:
            raise SystemExit("unknown group(s): %s" % ",".join(sorted(unbekannt)))
        k = [t for t in k if t["gruppe"] in g]
    return k


def kernel_bytes(arg, arbeit):
    import cpa_disk
    if arg == "original":
        return cpa_disk.original_kernel(arbeit)
    return open(arg, "rb").read()


def bootschirm(log, arbeit):
    """Host extractor `bootschirm`: the screen at the login prompt (the first `screen` block of the debugger log, taken by
    gastlauf right after `login:` appeared) = boot message of the kernel + prompt, followed by the line `login_in_time: ok`
    when the debugger found the prompt within its limit (`gscreen "login:" <limit>` = machine cycles; the number of cycles it
    needed is machine state and not part of the result).  Lines as text; plan 60 2.4: no masking here."""
    import cpa
    text = open(log, errors="replace").read()
    b = cpa.schirme(text)
    if not b:
        return None
    # the debugger may print progress lines ("  ... N cyc (Maschine) ...") between the command and the result when the host is loaded (plan 60 R7)
    m = re.search(r'gscreen "login:" (\d+)\n(?:\s+\.\.\. .*\n)*\s+screen matched after (\d+) cyc', text)
    zeile = "login_in_time: ok" if m and int(m.group(2)) <= int(m.group(1)) else "login_in_time: FAIL (prompt not found within the limit)"
    return ("\n".join(b[0]) + "\n" + zeile + "\n").encode("latin-1", "replace")


def _host_bootschirm(ctx, t):
    return bootschirm(ctx["log"], ctx["arbeit"])


def _host_swapreq(ctx, t):
    """Host extractor `swapreq`: every disk request of the root unit seen at the mailbox (watched in the job with `wpa`) lies in the buffer cache
    or inside the swap area of the root's disk type; the load did swap (tools/plus/swap_last.pruefe_zugriffe, the logic of test_plus_cpa_k65.py)."""
    import swap_last
    fmt, unit = (4, 4) if ctx.get("platte") else (ctx["wurzel"], 2)
    anf = swap_last.anfragen(open(ctx["log"], errors="replace").read())
    z = []
    try:
        schreiben, ende = swap_last.pruefe_zugriffe(anf, fmt, unit)
        z.append("swap_requests: ok")
        ab, zahl = swap_last.SWAP[fmt]
        z.append("swap_beyond_old_area: ok" if fmt != 3 or ende > ab + 244 else "swap_beyond_old_area: FAIL end=%d" % ende)
    except AssertionError as e:
        z.append("swap_requests: FAIL %s" % str(e).replace("\n", " ")[:300])
    z.append("end: ok")
    return ("\n".join(z) + "\n").encode()


def _host_diskcheck(ctx, t):
    """Host extractor `diskcheck`: `k1520disktool check --full` of every floppy image the job used, after its last boot: the independent counterpart of
    icheck/dcheck of the guest.  Line per image: `NAME: ok` (clean), `NAME: warnings=N` (exit 1: warnings only, e.g. the orphan inode that the delivered
    DISK-ROOT carries), `NAME: FAIL ...` (errors)."""
    import emu
    d = ctx["dirs"][-1]
    imgs = [(n[:-4], os.path.join(d, n)) for n in sorted(os.listdir(d)) if n.endswith(".hfe") and n != "boot4.hfe"]
    # floppies that a test damages on purpose (catalog PLATTEN[...]["pruefen"] False: m1 of the F7 test) are not checked; d<k> = ctx["platten"][k]
    imgs = [(n, p) for n, p in imgs if not (re.fullmatch(r"d\d+", n) and int(n[1:]) < len(ctx.get("platten", []))
                                            and not kat.PLATTEN.get(ctx["platten"][int(n[1:])], {}).get("pruefen", True))]
    if ctx["wurzel_img"]:
        imgs = [(n, p) for n, p in imgs if n != "root"] + [("root", ctx["wurzel_img"])]
    z = []
    for n, p in imgs:
        r = subprocess.run(emu.tool_cmd("k1520disktool") + ["check", p, "--full"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=WURZEL)
        out = r.stdout.decode("latin-1")
        if r.returncode == 0:
            z.append("%s: ok" % n)
        elif r.returncode == 1:
            w = len([x for x in out.splitlines() if re.search(r"warn|WARN|Warn", x)])
            z.append("%s: warnings=%d" % (n, w))
        else:
            z.append("%s: FAIL exit %d %s" % (n, r.returncode, " ".join(out.split())[-200:]))
    z.append("end: ok")
    return ("\n".join(z) + "\n").encode()


HOST = {"bootschirm": _host_bootschirm, "swapreq": _host_swapreq, "diskcheck": _host_diskcheck,
        "extern": None}         # extern: made by kregress_lauf.extern_ergebnis from the log of the command (BAU, LAST), not in a guest session


def swapps_regel(text):
    """The `ps` and `pstat -p` output of the swap load (psl, `==`, pstl): ps names the swapped children (a child that is not in core shows `SLP`/`RUN`
    without the `*` and its command line `/tmp/swl 8`), ps itself is there, and pstat -p lists the processes (at least 4 children + 3 others).
    Which child is where depends on timing, so the output is judged by this rule and not compared (catalog: soll False)."""
    ps, _, pst = text.replace("\r", "").partition("\n==\n")
    m = []
    ausgelagert = [z for z in ps.splitlines() if re.search(r"(slp|SLP|RUN) ", z) and "swl" in z]
    if not ausgelagert:
        m.append("ps shows no swapped child")
    if not all(re.search(r"/tmp/swl [48]\b", z) for z in ausgelagert):
        m.append("a swapped child with a wrong command line")
    if not re.search(r"\bps\b", ps):
        m.append("ps does not list itself")
    zeilen = [z for z in pst.splitlines() if re.match(r"^[0-9A-F]{4} ", z, re.I)]
    if len(zeilen) < 4 + 3:
        m.append("pstat -p lists only %d processes" % len(zeilen))
    return m


def diskcheck_regel(text):
    """Result of the host extractor `diskcheck`: `NAME: ok` or `NAME: warnings=N` per image (anything else is a failure), last line `end: ok`."""
    z = [x.rstrip() for x in text.replace("\r", "").split("\n") if x.strip()]
    m = [x for x in z[:-1] if not re.fullmatch(r"[a-z0-9_]+: (ok|warnings=\d+)", x)]
    if not z or z[-1] != "end: ok" or len(z) < 4:
        m.append("incomplete result (need the images of the job and a final 'end: ok')")
    return m


def kons_regel(text, orphan=False):
    """KONS (icheck + dcheck of the guest on the raw devices of the four file systems after a sync): per file system the icheck lines `files`, `used`,
    `free`, `missing 0` and the device line of icheck and of dcheck (dcheck prints nothing else when the directories are fine); nothing else may
    be there (a `dup`, `bad`, `missing N` or a dcheck complaint is a finding).  The second boot's text also holds `ksave_*: ok` and the `ls -l` of the
    saved files.  orphan: the delivered 8 x 512 root DISK-ROOT (type 2) carries an orphan inode 26 (link count 1, no directory entry; the host check
    reports it as a warning too), which dcheck prints for /dev/rrk2: that one complaint is accepted there (and only there)."""
    m, dev, miss = [], 0, 0
    for z in [x.rstrip() for x in text.replace("\r", "").split("\n") if x.strip()]:
        if re.fullmatch(r"ksave_\w+: ok", z) or re.match(r"-rw", z):
            continue
        if orphan and (re.fullmatch(r"\s*entries\s+link cnt", z) or re.fullmatch(r"26\s+0\s+1", z)):
            continue
        if re.fullmatch(r"/dev/rrk[0-3]:", z):
            dev += 1
        elif re.fullmatch(r"files\s+\d+ \(r=\d+,d=\d+,b=\d+,c=\d+\)", z) or re.fullmatch(r"used\s+\d+ \(i=\d+,ii=\d+,iii=\d+,d=\d+\)", z) \
                or re.fullmatch(r"free\s+\d+", z):
            pass
        elif re.fullmatch(r"missing\s+0", z):
            miss += 1
        else:
            m.append("unexpected line: %s" % z)
    if dev != 8 or miss != 4:
        m.append("expected 8 device lines (icheck + dcheck of 4 file systems) and 4 `missing 0`, got %d and %d" % (dev, miss))
    return m


def bau_regel(text):
    """BAU (result text of kregress_lauf.extern_ergebnis, job bau): the fixpoint run says `FIXPUNKT: ja` (K1 == K2, work tests without failure) and the
    kernel K1 built from the sources is the candidate (same sha256: the candidate IS the build of the checked-in sources)."""
    d = dict(re.findall(r"^(\w+): (.*)$", text, re.M))
    m = []
    if d.get("fixpunkt") != "ja":
        m.append("self-build fixpoint: %s (see the log of the job bau)" % d.get("fixpunkt", "no result"))
    if d.get("k1_sha256") != d.get("kandidat_sha256"):
        m.append("the kernel built from the sources (K1 %s) is not the candidate (%s)" % (d.get("k1_sha256"), d.get("kandidat_sha256")))
    return m


def last_regel(text):
    """LAST (jobs ergA, ergB, xcc): every program `RESULT <group> <name> ok`, the last line of the tool `LAST <group>: n ok, 0 FAIL`, and as many
    results as programs expected (a command killed at its wall clock limit has no LAST line)."""
    z = [x for x in text.replace("\r", "").split("\n") if x.strip()]
    res = [x for x in z if x.startswith("RESULT ")]
    m = ["%s" % x for x in res if not re.fullmatch(r"RESULT \w+ \S+ ok.*", x)]
    erwartet = [int(x.split()[1]) for x in z if x.startswith("expected: ")]
    if not any(x.startswith("LAST ") for x in z):
        ex = [x for x in z if x.startswith("exit: ")]
        m.append("no LAST line: the command ended early (%d results of %s expected, %s; exit 124 = wall clock limit, 77 = tool chain/prerequisite missing)" % (
            len(res), erwartet[0] if erwartet else "?", ex[0] if ex else "no exit"))
    elif not any(re.fullmatch(r"LAST \w+: \d+ ok, 0 FAIL", x) for x in z):
        m.append("LAST line reports failures")
    if erwartet and len(res) != erwartet[0]:
        m.append("%d results, %d programs expected" % (len(res), erwartet[0]))
    return m


EIGENE_REGELN["bau"] = bau_regel
EIGENE_REGELN["last"] = last_regel
EIGENE_REGELN["swapps"] = swapps_regel
EIGENE_REGELN["kons"] = kons_regel
EIGENE_REGELN["kons_t2"] = lambda text: kons_regel(text, True)
EIGENE_REGELN["diskcheck"] = diskcheck_regel


def test_medium(t):
    """The medium the session of test t ran on (set by sammle from job.json)."""
    return t.get("medium", "diskette")


def bewerten_test(t, referenz, erg, lage=False):
    """-> (status, modus, messages, diff).  status 'gleich' | 'ABWEICHUNG'."""
    import gastbau
    roh = erg.get(t["name"])
    if roh is None:
        return "ABWEICHUNG", "-", ["no result file /tmp/%s" % t["name"]], ""
    text = roh.decode("latin-1")
    # plausibility rule on the raw text (always, when the test has one); with soll False it is the only judge
    regel = []
    if t["regel"]:
        regel = EIGENE_REGELN[t["regel"]](text) if t["regel"] in EIGENE_REGELN else gastbau.bewerten(t["regel"], text)
        regel = ["rule %s: %s" % (t["regel"], x) for x in regel]
    if not t["soll"]:
        return ("ABWEICHUNG" if regel else "gleich"), "regel", regel, ""
    # reference plus: the plus kernels share the expected outputs, but their BSS follows the switches and every change (plan 65 L4 added
    # 156 bytes: init's LINK in `pstat -p` became nonzero), so the address-derived columns are masked as for LAGE
    lage = lage or referenz != "original"
    ist = normalisieren(t, text, lage)
    refs = kat.RUECKFALL[referenz]
    if referenz == "em1024" and os.environ.get("MUTOS_EM", "").endswith("+4m"):
        refs = (SOLL_4M,) + refs
    for r in refs:
        p = soll_pfad(r, t["soll_von"] or t["name"])
        if os.path.isfile(p):
            break
    if not os.path.isfile(p):
        return "ABWEICHUNG", "soll", ["expected output missing: %s" % os.path.relpath(p, WURZEL)] + regel, ""
    soll = open(p, encoding="latin-1").read()
    if "sekunde" in t["normal"]:                 # the reference holds the seconds of the recorded run (b6): mask them like the output
        soll = _sekunde(soll)
        if _anderer_takt():
            soll, ist = _tageszeit(soll), _tageszeit(ist)
    if "pstat_p" in t["normal"]:                   # the reference holds the raw TI (p_time) of the recorded run: mask it like the actual output
        soll = _pstat_p_zeit(soll.rstrip("\n")) + "\n"
    if lage and "pstat_p" in t["normal"]:          # the expected output is compared under the same extra masks (_pstat_p_lage)
        soll = _pstat_p_lage(soll.rstrip("\n")) + "\n"
    if test_medium(t) == "platte":
        if t["name"] != "la_swap":
            soll = platte_angleichen(t["name"], soll)
        ist = platte_angleichen(t["name"], ist)
    if soll == ist:
        return ("ABWEICHUNG" if regel else "gleich"), "soll", regel, ""
    d = "".join(difflib.unified_diff(soll.splitlines(True), ist.splitlines(True), "soll", "ist"))
    return "ABWEICHUNG", "soll", ["output differs from %s" % os.path.relpath(p, WURZEL)] + regel, d


def fuehre_aus(a, tests, kern, kernel_arg=None, arbeit=None):
    """Run the guest jobs of `tests` (one job in this process, several as parallel processes).  -> ({result file: bytes|None}, wall clock seconds,
    {job: seconds}, {job: hang record}).  The job folders are <arbeit>/<job>; the raw result files stay in <arbeit>/<job>/ergebnis.
    Extern jobs (BAU, LAST) make their result text from the log of the command."""
    import kregress_lauf as L
    arbeit = os.path.abspath(arbeit or a.arbeit)
    kernel_arg = kernel_arg or a.kernel
    jobs = L.jobs_von(tests)
    t0 = time.time()
    fertig = L.parallel(jobs, kernel_arg, arbeit)
    return sammle(jobs, fertig, kern, arbeit, time.time() - t0)


def sammle(jobs, fertig, kern, arbeit, dauer):
    """Collect the results of finished jobs (`fertig` = {job: (exit code, seconds)}).  -> as fuehre_aus."""
    import kregress_lauf as L
    erg, dauern, haenger = {}, {}, {}
    sha = hashlib.sha256(kern).hexdigest()
    for j, ts in jobs:
        rc, sek = fertig[j]
        dauern[j] = sek
        jd = os.path.join(arbeit, j)
        if kat.JOBS[j].get("extern"):
            for t in ts:
                erg[t["name"]] = L.extern_ergebnis(j, jd, sha, rc)
            if rc == 124:
                haenger[j] = {"test": ts[0]["name"], "marker": None, "cap": None, "grund": "wanduhr", "boot": 1, "muster": None}
            continue
        e = L.lies_ergebnis(jd, ts)
        h = None
        if os.path.isfile(os.path.join(jd, "job.json")):
            jj = json.load(open(os.path.join(jd, "job.json")))
            h = jj.get("haenger")
            for t in ts:
                t["medium"] = jj.get("medium", "diskette")
        elif rc == 124:
            h = {"test": None, "marker": None, "cap": None, "grund": "wanduhr", "boot": 1, "muster": "job process"}
        if h:
            haenger[j] = h
        if rc and not h:
            print("FAILURE: job %s ended with exit %d, see %s" % (j, rc, os.path.join(jd, "job.log")))
        erg.update(e)
    return erg, dauer, dauern, haenger


def haenger_urteil(t, tests, haenger):
    """A job that ended at a hang (record `haenger[job]`): -> message for the test `t` or None.  Tests are in run order (first boot, then second);
    the test at the hang and every later one (and the host-only tests, which are made after the run) count as failed."""
    h = haenger.get(t["job"])
    if not h:
        return None
    reihe = [x for x in tests if x["job"] == t["job"]]
    reihe = [x for x in reihe if x["boot"] == 1] + [x for x in reihe if x["boot"] == 2]
    ort = h["test"] or ("boot (%s)" % h["muster"])
    warum = "%d cycles without the marker" % h["cap"] if h["grund"] == "cap" else "wall clock limit"
    if h["test"] is None:
        return "hang before the first test: %s (%s)" % (ort, warum)
    if t["name"] == h["test"]:
        return "Haenger bei %s (marker %s: %s)" % (ort, h["marker"], warum)
    if t["host"] or reihe.index(t) > reihe.index(next(x for x in reihe if x["name"] == h["test"])):
        return "not run: the job ended at the hang at %s" % ort
    return None


def bericht(kernel_arg, kern, referenz, stufe, tests, erg, dauer, jpfad, dauern=None, haenger=None, lage=False):
    res = []
    for t in tests:
        s, modus, m, d = bewerten_test(t, referenz, erg, lage)
        hu = haenger_urteil(t, tests, haenger or {})
        if hu:
            s, modus, m, d = "ABWEICHUNG", "haenger", [hu], ""
        res.append({"name": t["name"], "gruppe": t["gruppe"], "stufe": t["stufe"], "job": t["job"], "medium": test_medium(t), "status": s, "modus": modus, "meldungen": m, "diff": d})
    for r in res:
        print("%-9s %-6s %-5s %-10s (%s)" % (r["name"], r["gruppe"], r["job"], r["status"], r["modus"]))
        for m in r["meldungen"]:
            print("    FAILURE: %s" % m)
        if r["diff"]:
            print(r["diff"].rstrip())
    n = sum(1 for r in res if r["status"] != "gleich")
    print("kregress: %d tests, %d deviation(s) -- kernel %s, reference %s, stage %d, wall clock %.0f s%s" % (
        len(res), n, kernel_arg, referenz, stufe, dauer, "".join(", %s %.0f s" % (j, v) for j, v in sorted((dauern or {}).items()))))
    print("on the hard disk: %s" % (" ".join(sorted({t["job"] for t in tests if test_medium(t) == "platte"})) or "no session"))
    json.dump({"kernel": kernel_arg, "sha256": hashlib.sha256(kern).hexdigest(), "referenz": referenz, "stufe": stufe,
               "dauer_s": round(dauer, 1), "job_dauer_s": {j: round(v, 1) for j, v in (dauern or {}).items()}, "abweichungen": n, "tests": res},
              open(jpfad, "w"), indent=1)
    print("JSON:", jpfad)
    return n == 0


def lage_varianten(a):
    """-> list of (variant, is control): the kernel variants of the group LAGE for this run (`--lage-variante` overrides, `--lage-kontrolle` adds the
    control variants that must turn red)."""
    if a.lage_variante:
        return [(v.strip(), v.strip() in kat.LAGE_KONTROLLE) for v in a.lage_variante.split(",")]
    return [(v, False) for v in kat.LAGE_VARIANTEN] + ([(v, True) for v in kat.LAGE_KONTROLLE] if a.lage_kontrolle else [])


def cmd_lauf3(a, tests, kern):
    """Stage 3 (plan 60 R6): everything of stage 2 for the candidate, plus BAU (self-build fixpoint), LAST (V7 additions, xcc subset) and LAGE: the kernel
    variants with the BSS moved (gastbau.VARIANTEN pad*) are BUILT (on the host, plan 72; MUTOS_GASTBAU=1: in the guest), then each runs the jobs s1 (stage 1 against the Soll) and la (work tests
    + swap load in one session).  All commands side by side, at most 4 emulator processes, the longest first.  Report per kernel."""
    import gastbau
    import kregress_lauf as L
    arbeit = os.path.abspath(a.arbeit)
    jobs = L.jobs_von(tests)
    items = []
    ziel = kat.ziel_fuer(a.referenz)             # plan 61: the EM1024 kernel has its own variants, fixpoint and board
    mit_lage = not a.nur or "LAGE" in {x.strip().upper() for x in a.nur.split(",")}
    varianten = lage_varianten(a) if mit_lage and not a.jobs and a.kernel != "original" else []
    vk = {}                                     # variant -> kernel file (built or prebuilt)
    for v, _ in varianten:
        if a.lage_kernel:
            pf = os.path.join(a.lage_kernel, "mutos_1216.kreg-" + v)
            vk[v] = pf if os.path.isfile(pf) else None
        else:
            pf = os.path.join(arbeit, "lage", "bau_" + v, "mutos_1216")
            vk[v] = pf
            items.append({"name": "bau_" + v, "argv": L.GASTBAU + ["bauen", "--arbeit", os.path.dirname(pf), "--var", v] + gastbau.weg_argumente()
                          + (["--ziel", ziel] if ziel != "em256" else []),
                          "deps": [], "limit": 3600, "log": os.path.join(arbeit, "lage", "bau_%s.log" % v)})
    for j, ts in jobs:
        jd = os.path.join(arbeit, j)
        items.append(L.extern_item(j, a.kernel, jd, ziel) if kat.JOBS[j].get("extern") else L.job_item(j, j, a.kernel, jd, ts))
    vtests = [t for t in tests if t["job"] in kat.LAGE_JOBS]
    for v, _ in varianten:
        for j in kat.LAGE_JOBS:
            ts = [t for t in vtests if t["job"] == j]
            f = vk[v]
            items.append(L.job_item("%s_%s" % (v, j), j, (lambda f=f: f if f and os.path.isfile(f) else None), os.path.join(arbeit, "lage", v, j), ts,
                                    deps=[] if a.lage_kernel else ["bau_" + v]))
    t0 = time.time()
    fertig = L.plan(items)
    gesamt = time.time() - t0
    ok_alle = True
    # candidate: the usual report (stage 1/2 jobs, BAU, LAST, and the job la of the group LAGE with the candidate itself)
    erg, _, dauern, haenger = sammle(jobs, fertig, kern, arbeit, gesamt)
    ok = bericht(a.kernel, kern, a.referenz, 3, tests, erg, gesamt, a.json or os.path.join(arbeit, "kregress.json"), dauern, haenger)
    ok_alle = ok_alle and ok
    # kernel variants
    for v, kontrolle in varianten:
        f = vk[v]
        print("\n==== LAGE %s%s: kernel %s" % (v, " (control: must turn red)" if kontrolle else "", f))
        if not f or not os.path.isfile(f):
            print("FAILURE: kernel variant %s not built (see %s)" % (v, os.path.join(arbeit, "lage", "bau_%s.log" % v)))
            ok_alle = False
            continue
        vb = open(f, "rb").read()
        m = re.search(r"^kernel(?: \w+)?: text\+data \d+ = (\w+); BSS (\w+)\.\.(\w+)", open(os.path.join(arbeit, "lage", "bau_%s.log" % v), errors="replace").read(), re.M) \
            if not a.lage_kernel and os.path.isfile(os.path.join(arbeit, "lage", "bau_%s.log" % v)) else None
        if m:
            print("BSS %s..%s (text + data %s)" % (m.group(2), m.group(3), m.group(1)))
        vj = [(j, [t for t in vtests if t["job"] == j]) for j in kat.LAGE_JOBS]
        vf = {j: fertig["%s_%s" % (v, j)] for j in kat.LAGE_JOBS}
        verg, _, vd, vh = sammle(vj, vf, vb, os.path.join(arbeit, "lage", v), max(x[1] for x in vf.values()))
        vok = bericht("%s (%s)" % (f, v), vb, a.referenz, 3, vtests, verg, max(x[1] for x in vf.values()), os.path.join(arbeit, "lage", v, "kregress.json"), vd, vh, lage=True)
        if kontrolle:
            print("LAGE %s: control %s" % (v, "found (red, as expected)" if not vok else "NOT found: the method does not see the fault"))
            ok_alle = ok_alle and not vok
        else:
            ok_alle = ok_alle and vok
    print("\nstage 3: %s, wall clock %.0f s" % ("all green" if ok_alle else "DEVIATIONS", gesamt))
    return 0 if ok_alle else 1


def c2_platte(a):
    """plan 68 M2: `cc -O` on an EM1024 kernel needs the c2 of mutos-plus on the usr disk."""
    if kat.ziel_fuer(a.referenz) == "em1024":
        import basisbau
        basisbau.usr_em1024(a.arbeit)


def emopt_takt(mhz, alt):
    """MUTOS_EMOPT (more emulator options, read by cpa_lauf/hdrun; the job processes inherit it) with the U8001 clock `mhz`."""
    return ((alt + " ") if alt else "") + "--em-mhz %d" % mhz


def cmd_lauf(a):
    c2_platte(a)
    tests = auswaehlen(a.stufe, a.nur, a.kernel, a.jobs)
    if not tests:
        print("no tests selected")
        return 1
    uebersprungen = [t["name"] for t in auswaehlen(a.stufe, a.nur, None, a.jobs) if t not in tests]
    if uebersprungen:
        print("skipped for the original kernel (plus only): %s" % " ".join(uebersprungen))
    f = stufe0()
    if f:
        print("\n".join("FAILURE (stage 0): " + x for x in f))
        return 1
    kern = kernel_bytes(a.kernel, a.arbeit)
    print("kernel %s: %d B sha256 %s; reference %s; %d tests" % (a.kernel, len(kern), hashlib.sha256(kern).hexdigest(), a.referenz, len(tests)))
    if a.stufe == 3:
        return cmd_lauf3(a, tests, kern)
    erg, dauer, dauern, haenger = fuehre_aus(a, tests, kern)
    ok = bericht(a.kernel, kern, a.referenz, a.stufe, tests, erg, dauer, a.json or os.path.join(a.arbeit, "kregress.json"), dauern, haenger)
    return 0 if ok else 1


def cmd_soll(a):
    """Record expected outputs (deliberate: the diff is committed with a reason).  Only tests with soll True are written (--test NAME,...: only those; for
    the reference `plus` only the tests whose output differs wantedly from the original)."""
    c2_platte(a)
    os.environ["MUTOS_KREGRESS_MEDIUM"] = "diskette"     # expected outputs are recorded from floppies (plan 71 T1: platte_angleichen)
    tests = [t for t in auswaehlen(a.stufe, a.nur, a.kernel, a.jobs) if t["soll"] and not t["soll_von"]]
    if a.test:
        w = {x.strip() for x in a.test.split(",")}
        tests = [t for t in tests if t["name"] in w]
    if not tests:
        print("no test with expected output (soll True) selected; nothing to record")
        return 0
    kern = kernel_bytes(a.kernel, a.arbeit)
    erg, dauer, dauern, haenger = fuehre_aus(a, tests, kern)
    if haenger:
        print("FAILURE: hang in job(s) %s, nothing recorded" % " ".join(sorted(haenger)))
        return 1
    print("guest runs: wall clock %.0f s%s" % (dauer, "".join(", %s %.0f s" % (j, v) for j, v in sorted(dauern.items()))))
    for t in tests:
        roh = erg.get(t["name"])
        if roh is None:
            print("FAILURE: %s: no result" % t["name"])
            return 1
        p = soll_pfad(a.referenz, t["name"], a.soll_dir)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="latin-1").write(normalisieren(t, roh.decode("latin-1")))
        print("recorded", os.path.relpath(p, WURZEL))
    return 0


def cmd_job(a):
    """Internal: one guest session of one job (started by kregress_lauf.parallel).  Result files in <arbeit>/ergebnis."""
    import kregress_lauf as L
    namen = set(a.tests.split(","))
    tests = [t for t in kat.katalog() if t["job"] == a.job and t["name"] in namen]
    kern = kernel_bytes(a.kernel, a.arbeit)
    erg, dauer, haenger = L.lauf_job(a.job, tests, kern, a.arbeit, HOST)
    return 3 if haenger else 0           # exit 3: the job ended at a hang (details in job.json)


def programme():
    """All test programs of userspace/kregress/src (names of the .c files)."""
    return sorted(f[:-2] for f in os.listdir(SRC_DIR) if f.endswith(".c"))


def fertig_stand(name, wz=None):
    """'aktuell' | 'veraltet' | 'fehlt' of fertig/NAME.bin; the tool chain hash is compared when `wz` is given."""
    b, q = (os.path.join(FERTIG_DIR, name + e) for e in (".bin", ".quelle"))
    if not (os.path.isfile(b) and os.path.isfile(q)):
        return "fehlt"
    z = open(q).read().split("\n")
    if z[0].strip() != quellhash(name) or (wz is not None and (len(z) < 2 or z[1].strip() != "werkzeug " + wz)):
        return "veraltet"
    return "aktuell"


def cmd_bauen(a):
    """Build the test programs in the guest with the original cc (`cc -O -s`, as erg.py) into fertig/NAME.bin + NAME.quelle
    (line 1 sha256 of the sources, line 2 'werkzeug <sha256>' of the guest tool chain).  Current ones are skipped (--neu forces)."""
    import cpa_disk
    sys.path.insert(0, os.path.join(WURZEL, "tools", "userspace"))
    import erg
    import uspace as U
    alle = programme()
    namen = a.namen or alle
    for n in namen:
        if n not in alle:
            raise SystemExit("bauen: no source userspace/kregress/src/%s.c" % n)
    try:
        wz = erg.werkzeug_hash()
    except U.Fehlt as e:
        raise cpa_disk.Fehlt("tool chain disks (%s)" % e)
    for n in alle:
        print("%-8s %s" % (n, fertig_stand(n, wz)))
    todo = [n for n in namen if a.neu or fertig_stand(n, wz) != "aktuell"]
    if not todo:
        print("bauen: nothing to build")
        return 0
    varianten = {}
    for n in todo:
        c = open(os.path.join(SRC_DIR, n + ".c"), encoding="latin-1").read()
        if n in EXTRA:               # several modules: cc -c each, then link in this order (.c first)
            v = {n + ".c": c}
            for f in EXTRA[n]:
                v[f] = open(os.path.join(SRC_DIR, f), encoding="latin-1").read()
            varianten[n] = v
        else:
            varianten[n] = c
    erg_ = U.gast_bauen(os.path.join(a.arbeit, "bau"), varianten, flags="-O -s", parallel=4)
    os.makedirs(FERTIG_DIR, exist_ok=True)
    fehl = 0
    for n in todo:
        r = erg_[n]
        if r["err"].strip():
            print("%s: cc messages:\n%s" % (n, r["err"].strip()))
        if bau_fehler(r["err"]):
            print("FAILURE: %s: the build reported errors (%s), nothing stored" % (n, bau_fehler(r["err"])))
            fehl += 1
            continue
        if not r["bin"]:
            print("FAILURE: %s: no binary" % n)
            fehl += 1
            continue
        open(os.path.join(FERTIG_DIR, n + ".bin"), "wb").write(r["bin"])
        open(os.path.join(FERTIG_DIR, n + ".quelle"), "w").write(erg._quelle_text(quellhash(n), wz))
        print("%s: stored fertig/%s.bin (%d B)" % (n, n, len(r["bin"])))
    return 1 if fehl else 0


def cmd_fristen(a):
    """Plan 60 R6: collect the measured marker times of healthy runs (<job>/job.json `zyklen`, below the folders given) -> tests/kregress/fristen.json
    (the longest time per test over all of them and the file as it was); the caps of the markers are kat.FRIST_FAKTOR x that (kat.frist_fuer)."""
    for medium in ("diskette", "platte"):
        fristen_medium(a, medium)
    return 0


def fristen_medium(a, medium):
    """`fristen` for the job.json files of one medium."""
    datei = kat.fristen_datei(medium)
    gem = json.load(open(datei))["gemessen"] if os.path.isfile(datei) else {}
    neu = {}
    for d in a.ordner:
        for dp, _, fn in os.walk(d):
            if "job.json" in fn:
                j = json.load(open(os.path.join(dp, "job.json")))
                if j.get("medium", "diskette") != medium:
                    continue
                if j.get("haenger"):
                    print("ignored (job ended at a hang): %s" % dp)
                    continue
                for n, c in (j.get("zyklen") or {}).items():
                    neu[n] = max(neu.get(n, 0), c)
    if not neu:
        return
    for n in sorted(neu):
        gem[n] = max(gem.get(n, 0), neu[n])
    print("%s: %d tests measured in this run, %d in the file after merging; longest marker time:" % (medium, len(neu), len(gem)))
    for n in sorted(gem, key=lambda x: -gem[x])[:12]:
        print("  %-12s %12d cycles -> cap %d" % (n, gem[n], kat.frist_fuer(n, gem)))
    if a.schreiben:
        json.dump({"hinweis": "longest time per test (cycles) of one marker in healthy runs; cap = FRIST_FAKTOR x this, at least FRIST_MIN "
                              "(tools/plus/kregress_katalog.py); written by `kregress.py fristen --schreiben`", "gemessen": {n: gem[n] for n in sorted(gem)}},
                  open(datei, "w"), indent=1)
        open(datei, "a").write("\n")
        print("written:", os.path.relpath(datei, WURZEL))


def cmd_stufe0(a):
    f = stufe0()
    for x in f:
        print("FAILURE:", x)
    print("stage 0: %s (%d tests)" % ("ok" if not f else "%d failure(s)" % len(f), len(kat.katalog())))
    return 1 if f else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("lauf", "soll"):
        p = sp.add_parser(n)
        p.add_argument("--stufe", type=int, default=1, choices=(1, 2, 3), help="all tests up to this stage (default 1)")
        p.add_argument("--kernel", required=True, help="'original' or a kernel file")
        p.add_argument("--referenz", choices=kat.REFERENZEN, default="original")
        p.add_argument("--arbeit", required=True)
        p.add_argument("--em", choices=("em256", "em1024", "em1024+mapper", "em1024+mapper+4m"), help="emulator board of the guest sessions (default em256, plan 61)")
        p.add_argument("--em-mhz", type=int, choices=range(1, 21), metavar="MHZ", help="clock of the U8001 in the guest sessions (default 4, plan 70)")
        p.add_argument("--medium", choices=("diskette", "platte"), help="platte (default): the sessions of kregress_katalog.PLATTE_JOBS start from "
                       "the GIDE hard disk; diskette: every session from floppies (the original kernel always)")
        p.add_argument("--nur", help="comma separated groups")
        p.add_argument("--jobs", help="comma separated jobs (s1 g2 sw sw3 t2 t3 mem la bau ergA ergB xcc): only the tests of these guest sessions")
        p.add_argument("--json", help="JSON report path (default <arbeit>/kregress.json)")
        p.add_argument("--lage-variante", help="stage 3: comma separated kernel variants of the group LAGE instead of kregress_katalog.LAGE_VARIANTEN")
        p.add_argument("--lage-kontrolle", action="store_true", help="stage 3: also the control variants (spoiled kernels that must turn red)")
        p.add_argument("--lage-kernel", help="stage 3: folder with prebuilt variant kernels mutos_1216.kreg-<variant> (else they are built in the guest)")
        if n == "soll":
            p.add_argument("--test", help="comma separated test names (record only these)")
            p.add_argument("--soll-dir", help="write below this folder instead of tests/kregress/soll (for the second recording)")
    sp.add_parser("stufe0")
    fr = sp.add_parser("fristen")
    fr.add_argument("ordner", nargs="+", help="work folders of healthy runs (searched for job.json)")
    fr.add_argument("--schreiben", action="store_true", help="write tests/kregress/fristen.json")
    j = sp.add_parser("job")
    j.add_argument("--job", required=True)
    j.add_argument("--kernel", required=True)
    j.add_argument("--arbeit", required=True)
    j.add_argument("--tests", required=True)
    b = sp.add_parser("bauen")
    b.add_argument("namen", nargs="*")
    b.add_argument("--neu", action="store_true", help="build even when fertig/ is current")
    b.add_argument("--arbeit", default="/tmp/mplus/kregress_bau", help="work folder of the guest build")
    a = ap.parse_args(argv)
    if a.cmd in ("lauf", "soll") and not a.em and kat.ziel_fuer(a.referenz) == "em1024":
        a.em = kat.BOARD_EM1024               # plan 61: the EM1024 kernel runs on the board with the mapper only
    if getattr(a, "em", None):
        os.environ["MUTOS_EM"] = a.em          # cpa_lauf reads it, the job processes inherit it
    if a.cmd in ("lauf", "soll") and a.medium:
        os.environ["MUTOS_KREGRESS_MEDIUM"] = a.medium      # read by kat.medium, the job processes inherit it
    if a.cmd in ("lauf", "soll") and a.em_mhz:
        os.environ["MUTOS_EMOPT"] = emopt_takt(a.em_mhz, os.environ.get("MUTOS_EMOPT"))
    try:
        if a.cmd == "stufe0":
            return cmd_stufe0(a)
        if a.cmd == "fristen":
            return cmd_fristen(a)
        if a.cmd == "bauen":
            return cmd_bauen(a)
        import cpa
        import cpa_disk
        import gast_as
        if cpa.fehlt(werkzeug=True):
            raise cpa_disk.Fehlt("emulator or CP/M tool chain")
        gast_as.pruefe_hilfsmittel()
        return {"lauf": cmd_lauf, "soll": cmd_soll, "job": cmd_job}[a.cmd](a)
    except Exception as e:                       # noqa: BLE001
        if type(e).__name__ == "Fehlt":
            print("skip: missing", e)
            return SKIP
        raise


if __name__ == "__main__":
    sys.exit(main())
