#!/usr/bin/env python3
"""Plan 60: kernel regression runner (branch mutos-plus).

  kregress.py lauf   --stufe N --kernel original|FILE [--referenz original|plus] --arbeit DIR [--nur GRUPPE,...] [--json F]
  kregress.py soll   --kernel original|FILE --referenz original|plus --arbeit DIR [--nur GRUPPE,...] [--stufe N]
  kregress.py bauen  [NAME ...] [--neu]  build the prebuilt test programs (userspace/kregress/src) in the guest into fertig/
  kregress.py stufe0                     host checks of the catalog (no guest)

`lauf` boots the kernel over CP/A (cpa_lauf), runs the commands of all selected tests in ONE guest session, fetches the result
files from /tmp, normalises them (section 2.4 of the plan) and compares them with the expected output
tests/kregress/soll/<referenz>/<name>.txt.  Tests without expected output (catalog field soll False) are judged by their rule alone; the rule of the others
(plausibility) is applied in addition to the comparison.  Report: text on stdout, JSON in <arbeit>/kregress.json (or --json).
Exit 0 = all equal, 1 = deviation, 77 = emulator / tool chain missing.
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import kregress_katalog as kat  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
SOLL_DIR = os.path.join(WURZEL, "tests", "kregress", "soll")
FERTIG_DIR = os.path.join(WURZEL, "userspace", "kregress", "fertig")
SRC_DIR = os.path.join(WURZEL, "userspace", "kregress", "src")
SKIP = 77
WANDUHR = 3600          # wall-clock limit of one guest run (s)


# ---- normalisation (plan 60 section 2.4): mask only what legitimately differs between runs --------------------------------

def _zeit(t):
    t = re.sub(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun) [A-Z][a-z]{2} [ 0-9]\d \d\d:\d\d:\d\d( [A-Z]{3,4})? \d{4}\b", "<DATE>", t)
    t = re.sub(r"\b[A-Z][a-z]{2} [ 0-9]\d (\d\d:\d\d|\d{4})\b", "<MTIME>", t)          # ls -l time stamps
    return t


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


def _pstat_p(t):
    """`pstat -p` (pp): per process the table address LOC, the pid PI (not 0, 1, 2), the CPU usage CP (time) and the kernel addresses in WCH,
    LINK and TEXT when they are not 0 (0 = no wait channel / not linked / no text: that stays visible)."""
    def a(f):
        f[0], f[7] = "<ADR>", "<CP>"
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


NORMAL = {"zeit": _zeit, "adressen": _adressen, "laufzeit": _laufzeit, "uhr": _uhr, "ps": _ps, "pstat_p": _pstat_p, "pstat_f": _pstat_f}


def normalisieren(test, text):
    """Normalise one result text: CR removed, trailing blanks stripped, empty lines dropped, then the masks of the test."""
    t = text.replace("\r", "")
    t = "\n".join(z.rstrip() for z in t.split("\n") if z.strip())
    for n in test["normal"]:
        t = NORMAL[n](t)
    return t + "\n" if t else ""


# ---- stage 0: host only -------------------------------------------------------------------------------------------------

def soll_pfad(referenz, name, wurzel=None):
    return os.path.join(wurzel or SOLL_DIR, referenz, name + ".txt")


def quelle_sha(pfad):
    return hashlib.sha256(open(pfad, "rb").read()).hexdigest()


# test programs (userspace/kregress/src/NAME.c) that need further source files (assembler stubs) in the build
EXTRA = {"kproc": ["kgetppid.s"]}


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
        if not t["befehle"] or not all(isinstance(b, (str, tuple)) for b in t["befehle"]):
            f.append("%s: no commands" % n)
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
            p = soll_pfad("original", n)
            if not os.path.isfile(p):
                f.append("%s: expected output missing: %s" % (n, os.path.relpath(p, WURZEL)))
        for pf, rel in t["extern"].items():
            if not os.path.isfile(os.path.join(WURZEL, rel)):
                f.append("%s: extern file %s missing (%s)" % (n, pf, rel))
        if t["host"] and t["host"] not in HOST:
            f.append("%s: unknown host extractor %s" % (n, t["host"]))
        for pf in t["fertig"]:
            b, q, s = (os.path.join(FERTIG_DIR, pf + e) for e in (".bin", ".quelle", ""))
            c = os.path.join(SRC_DIR, pf + ".c")
            if not (os.path.isfile(b) and os.path.isfile(q) and os.path.isfile(c)):
                f.append("%s: prebuilt program %s incomplete (need src/%s.c, fertig/%s.bin, fertig/%s.quelle)" % (n, pf, pf, pf, pf))
            elif quellhash(pf) != open(q).read().split("\n")[0].strip():
                f.append("%s: fertig/%s.quelle does not match src/%s.c (sha256)" % (n, pf, pf))
    # expected-output files without a catalog entry
    if os.path.isdir(SOLL_DIR):
        for ref in sorted(os.listdir(SOLL_DIR)):
            if ref not in kat.REFERENZEN:
                f.append("soll/%s: unknown reference" % ref)
                continue
            for fn in sorted(os.listdir(os.path.join(SOLL_DIR, ref))):
                if fn.endswith(".txt") and fn[:-4] not in namen:
                    f.append("soll/%s/%s: no test of that name in the catalog" % (ref, fn))
    return f


# ---- guest run ------------------------------------------------------------------------------------------------------------

def auswaehlen(stufe, nur=None):
    k = [t for t in kat.katalog() if t["stufe"] <= stufe]
    if nur:
        g = {x.strip().upper() for x in nur.split(",")}
        unbekannt = g - set(kat.GRUPPEN)
        if unbekannt:
            raise SystemExit("unknown group(s): %s" % ",".join(sorted(unbekannt)))
        k = [t for t in k if t["gruppe"] in g]
    return k


def bereitstellen(arbeit, tests):
    """Source disk D (/mnt): the files the selected tests need.  ALT files come from gastbau.testdateien, prebuilt programs from fertig/."""
    import gastbau
    pool = gastbau.testdateien(arbeit)
    brauch = set()
    for t in tests:
        brauch.update(t["dateien"])
    d = {}
    for n in sorted(brauch):
        if n in pool:
            d[n] = pool[n]
    for n in sorted(pool):                 # kernel headers: prf.c includes them
        if n.endswith(".h") and "prf.c" in brauch:
            d[n] = pool[n]
    for t in tests:
        for pf in t["fertig"]:
            d[pf] = open(os.path.join(FERTIG_DIR, pf + ".bin"), "rb").read()
        for pf, rel in t["extern"].items():
            d[pf] = open(os.path.join(WURZEL, rel), "rb").read()
    fehlt = sorted(brauch - set(d))
    if fehlt:
        raise SystemExit("files not available for the source disk: %s" % " ".join(fehlt))
    return d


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
    m = re.search(r'gscreen "login:" (\d+)\n\s+screen matched after (\d+) cyc', text)
    zeile = "login_in_time: ok" if m and int(m.group(2)) <= int(m.group(1)) else "login_in_time: FAIL (prompt not found within the limit)"
    return ("\n".join(b[0]) + "\n" + zeile + "\n").encode("latin-1", "replace")


HOST = {"bootschirm": bootschirm}


def gastlauf(kern, tests, arbeit):
    """One CP/A boot, all commands of all tests.  -> ({result file: bytes|None}, wall clock seconds)."""
    import cpa_disk
    import cpa_lauf
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    boot = cpa_disk.bootdiskette(arbeit, kernel=kern)
    befehle, rueck = [], []
    for t in tests:
        befehle += t["befehle"]
        rueck += [r for r in t["rueck"] if r not in rueck]
    aus = {}
    orig = cpa_lauf.vorspann

    def vorspann(a):
        # one `screen` right after the login prompt: the boot message is on it (it scrolls off during the run)
        return orig(a) + ["screen"]
    cpa_lauf.vorspann = vorspann
    try:
        erg = cpa_lauf.gast_befehle(os.path.join(arbeit, "boot"), bereitstellen(arbeit, tests), befehle, rueck, frist=20_000_000_000,
                                    ausgabe=aus, boot_hfe=boot, schirm=True,
                                    ausfuehrbar=["ps", "pstat"] + [p for t in tests for p in list(t["fertig"]) + list(t["extern"])],
                                    wanduhr=WANDUHR)
    finally:
        cpa_lauf.vorspann = orig
    for t in tests:
        if t["host"]:
            erg[t["name"]] = HOST[t["host"]](aus["log"], arbeit)
    print("guest run time (wall clock): %.0f s, log %s" % (aus["dauer"], aus["log"]))
    return erg, aus["dauer"]


def bewerten_test(t, referenz, erg):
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
    ist = normalisieren(t, text)
    p = soll_pfad(referenz, t["name"])
    if not os.path.isfile(p) and referenz != "original":
        p = soll_pfad("original", t["name"])
    if not os.path.isfile(p):
        return "ABWEICHUNG", "soll", ["expected output missing: %s" % os.path.relpath(p, WURZEL)] + regel, ""
    soll = open(p, encoding="latin-1").read()
    if soll == ist:
        return ("ABWEICHUNG" if regel else "gleich"), "soll", regel, ""
    d = "".join(difflib.unified_diff(soll.splitlines(True), ist.splitlines(True), "soll", "ist"))
    return "ABWEICHUNG", "soll", ["output differs from %s" % os.path.relpath(p, WURZEL)] + regel, d


def bericht(kernel_arg, kern, referenz, stufe, tests, erg, dauer, jpfad):
    res = []
    for t in tests:
        s, modus, m, d = bewerten_test(t, referenz, erg)
        res.append({"name": t["name"], "gruppe": t["gruppe"], "stufe": t["stufe"], "status": s, "modus": modus, "meldungen": m, "diff": d})
    for r in res:
        print("%-6s %-6s %-10s (%s)" % (r["name"], r["gruppe"], r["status"], r["modus"]))
        for m in r["meldungen"]:
            print("    FAILURE: %s" % m)
        if r["diff"]:
            print(r["diff"].rstrip())
    n = sum(1 for r in res if r["status"] != "gleich")
    print("kregress: %d tests, %d deviation(s) -- kernel %s, reference %s, stage %d" % (len(res), n, kernel_arg, referenz, stufe))
    json.dump({"kernel": kernel_arg, "sha256": hashlib.sha256(kern).hexdigest(), "referenz": referenz, "stufe": stufe,
               "dauer_s": round(dauer, 1), "abweichungen": n, "tests": res}, open(jpfad, "w"), indent=1)
    print("JSON:", jpfad)
    return n == 0


def cmd_lauf(a):
    tests = auswaehlen(a.stufe, a.nur)
    if not tests:
        print("no tests selected")
        return 1
    f = stufe0()
    if f:
        print("\n".join("FAILURE (stage 0): " + x for x in f))
        return 1
    kern = kernel_bytes(a.kernel, a.arbeit)
    print("kernel %s: %d B sha256 %s; reference %s; %d tests" % (a.kernel, len(kern), hashlib.sha256(kern).hexdigest(), a.referenz, len(tests)))
    erg, dauer = gastlauf(kern, tests, a.arbeit)
    ed = os.path.join(a.arbeit, "ergebnis")         # raw result files, for inspection (info files of the R2 programs too)
    os.makedirs(ed, exist_ok=True)
    for k, v in erg.items():
        if v is not None:
            open(os.path.join(ed, k), "wb").write(v)
    ok = bericht(a.kernel, kern, a.referenz, a.stufe, tests, erg, dauer, a.json or os.path.join(a.arbeit, "kregress.json"))
    return 0 if ok else 1


def cmd_soll(a):
    """Record expected outputs (deliberate: the diff is committed with a reason).  Only tests with soll True are written (--test NAME,...: only those; for
    the reference `plus` only the tests whose output differs wantedly from the original)."""
    tests = [t for t in auswaehlen(a.stufe, a.nur) if t["soll"]]
    if a.test:
        w = {x.strip() for x in a.test.split(",")}
        tests = [t for t in tests if t["name"] in w]
    if not tests:
        print("no test with expected output (soll True) selected; nothing to record")
        return 0
    kern = kernel_bytes(a.kernel, a.arbeit)
    erg, _ = gastlauf(kern, tests, a.arbeit)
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
        if not r["bin"]:
            print("FAILURE: %s: no binary" % n)
            fehl += 1
            continue
        open(os.path.join(FERTIG_DIR, n + ".bin"), "wb").write(r["bin"])
        open(os.path.join(FERTIG_DIR, n + ".quelle"), "w").write(erg._quelle_text(quellhash(n), wz))
        print("%s: stored fertig/%s.bin (%d B)" % (n, n, len(r["bin"])))
    return 1 if fehl else 0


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
        p.add_argument("--stufe", type=int, default=1, choices=(1, 2, 3))
        p.add_argument("--kernel", required=True, help="'original' or a kernel file")
        p.add_argument("--referenz", choices=kat.REFERENZEN, default="original")
        p.add_argument("--arbeit", required=True)
        p.add_argument("--nur", help="comma separated groups")
        p.add_argument("--json", help="JSON report path (default <arbeit>/kregress.json)")
        if n == "soll":
            p.add_argument("--test", help="comma separated test names (record only these)")
            p.add_argument("--soll-dir", help="write below this folder instead of tests/kregress/soll (for the second recording)")
    sp.add_parser("stufe0")
    b = sp.add_parser("bauen")
    b.add_argument("namen", nargs="*")
    b.add_argument("--neu", action="store_true", help="build even when fertig/ is current")
    b.add_argument("--arbeit", default="/tmp/mplus/kregress_bau", help="work folder of the guest build")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "stufe0":
            return cmd_stufe0(a)
        if a.cmd == "bauen":
            return cmd_bauen(a)
        import cpa
        import cpa_disk
        import gast_as
        if cpa.fehlt(werkzeug=True):
            raise cpa_disk.Fehlt("emulator or CP/M tool chain")
        gast_as.pruefe_hilfsmittel()
        return {"lauf": cmd_lauf, "soll": cmd_soll}[a.cmd](a)
    except Exception as e:                       # noqa: BLE001
        if type(e).__name__ == "Fehlt":
            print("skip: missing", e)
            return SKIP
        raise


if __name__ == "__main__":
    sys.exit(main())
