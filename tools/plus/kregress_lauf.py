"""Plan 60 R5: guest sessions ("jobs") of the kernel regression runner.

A job is one emulator process: boot over CP/A, run the commands of its tests in ONE session, fetch the result files from /tmp, and (when
tests of the job have `boot` 2) boot a second time from the very floppies the first boot left behind and run those.  Jobs differ in the root
disk (type 1, 2, 3), in the floppies that are swapped into drive D ("wechsel") and in whether the mailbox is watched (swap requests).
Several jobs run side by side as separate processes (`kregress.py lauf` starts `kregress.py job ...` for each); every job process patches the
globals of cpa_lauf for its own run, which is why jobs are processes and not threads.

Used by tools/plus/kregress.py.  The host extractors (`host` field of the catalog) get the context of the job:
  ctx = {"arbeit": job folder, "log": debugger log of the first boot, "log2": of the second boot or None, "dirs": folders of the boots,
         "wurzel": disk type of the root, "wurzel_img": path of the root image used instead of root.hfe or None, "job": job name}
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "disks"))
import kregress_katalog as kat  # noqa: E402
import kregress_platte  # noqa: E402
import seg0karte  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
FERTIG_DIR = pfade.ort("userspace", "kregress", "fertig")
FRIST = 20_000_000_000
EVICT = "cat\\s/usr/lib/libc.a>/dev/null;"      # typed before the marker of a floppy change: reads the buffers of /mnt out of the cache (see skript_flicken)


# ---- the loader table (M8KCFG patch block of M8KBOOT.COM): unit formats for the root type -------------------------------------

def konfig(formate, laufwerke=(0xFF,) * 4):
    """M8KBOOT.COM with the unit formats/drives set in its patch block (what the M8KCFG dialog would write); checksum fixed."""
    import cpa_disk
    com = open(os.path.join(cpa_disk.CPA, "m8kboot.com"), "rb").read()
    i = com.find(b"M8KCFG")
    assert i >= 0 and com.count(b"M8KCFG") == 1
    b = bytearray(com[i:i + 128])
    b[31:35] = bytes(laufwerke)
    b[36:40] = bytes(formate)
    b[127] = (-sum(b[:127])) % 256
    return com[:i] + bytes(b) + com[i + 128:]


def cmd_datei(arbeit, name):
    """A program of the cmd disk (bin/ or etc/) -> bytes (disktool get, read only)."""
    import gast_as
    import gastbau
    d = os.path.join(arbeit, "cmdbin")
    os.makedirs(d, exist_ok=True)
    sub = "etc" if name in kat.CMD_ETC else "bin"
    pf = os.path.join(d, sub, name)
    if not os.path.exists(pf):
        r = subprocess.run([gast_as.disktool(), "get", gast_as.disk(gastbau.CMD_HFE), sub + "/" + name, "--to", d],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode or not os.path.exists(pf):
            raise RuntimeError("disktool get %s/%s: %s" % (sub, name, r.stdout.decode("latin-1")))
    return open(pf, "rb").read()


def bereitstellen(arbeit, tests):
    """Source disk D (/mnt): the files the selected tests need.  ALT files come from gastbau.testdateien, programs of the cmd disk from
    cmd_datei, prebuilt programs from fertig/, swap load sources from swap_last, extern files of other projects."""
    import gastbau
    import swap_last
    pool = gastbau.testdateien(arbeit)
    pool["swl.c"] = swap_last.swl_c(os.environ.get("MUTOS_EM"))
    pool["swv.c"] = swap_last.SWV_C
    brauch = set()
    for t in tests:
        brauch.update(t["dateien"])
    d = {}
    for n in sorted(brauch):
        if n in pool:
            d[n] = pool[n]
        elif n in kat.CMD_BIN or n in kat.CMD_ETC:
            d[n] = cmd_datei(arbeit, n)
    for n in sorted(pool):                 # kernel headers: prf.c includes them
        if n.endswith(".h") and "prf.c" in brauch:
            d[n] = pool[n]
    for t in tests:
        for pf in t["fertig"]:
            d[pf] = open(os.path.join(FERTIG_DIR, pf + ".bin"), "rb").read()
        for pf, rel in t["extern"].items():
            d[pf] = open(pfade.ort(rel), "rb").read()
    fehlt = sorted(brauch - set(d))
    if fehlt:
        raise SystemExit("files not available for the source disk: %s" % " ".join(fehlt))
    return d


def platten_inhalt(name):
    """Content of the floppy PLATTEN[name] -> {file name: bytes|str}."""
    spec = kat.PLATTEN[name]
    d = {}
    for pf in spec.get("fertig", ()):
        d[pf] = open(os.path.join(FERTIG_DIR, pf + ".bin"), "rb").read()
    d.update(spec.get("text", {}))
    return d


def platten_programme(name, arbeit):
    """Programs of the cmd disk that PLATTEN[name] carries -> {name: bytes}."""
    return {n: cmd_datei(arbeit, n) for n in kat.PLATTEN[name].get("cmd", ())}


def befehle_uebersetzen(befehle):
    """Commands with ("wechsel", NAME[, "roh"]) -> (commands with ("wechsel", index), floppy names in index order (index 0 = main floppy),
    marker numbers of the change steps with eviction).  The marker numbers count as in gastlauf.skript: one per command, two per change."""
    namen = ["haupt"]
    aus, evict = [], []
    nr = 0
    for b in befehle:
        nr += 1
        if isinstance(b, tuple):
            n = b[1]
            if n == 0:
                i = 0
            else:
                if n not in namen:
                    namen.append(n)
                i = namen.index(n)
            if len(b) < 3 or b[2] != "roh":
                evict.append(nr)
            aus.append(("wechsel", i))
            nr += 1
        else:
            aus.append(b)
    return aus, namen, evict


def skript_flicken(text, wurzel, evict):
    """Changes of the generated debugger script: type 2 root (DISK-ROOT keeps mount/umount in /bin, not /etc); before the marker of a floppy
    change `cat /usr/lib/libc.a >/dev/null` (more than 20 blocks of another drive: the original kernel keeps the cached blocks of an unmounted
    device -- F7 -- and would read the old floppy's directory and super block for the new one; plan 60 R5: changes whose point is not F7 stay robust)."""
    if wurzel == 2:
        text = text.replace("/etc/mount", "/bin/mount").replace("/etc/umount", "/bin/umount")
    for nr in evict:
        a = "/etc/umount\\s/dev/rk3;cat\\s/tmp/fertig%d\\r" % nr
        if wurzel == 2:
            a = a.replace("/etc/", "/bin/")
        assert a in text, a
        text = text.replace(a, a.replace("cat\\s/tmp/fertig", EVICT + "cat\\s/tmp/fertig"))
    return text


def marken_zuordnung(tests):
    """-> {marker number: test name}: the numbering of gastlauf.skript (one marker per command, two per floppy change) over the commands of `tests`
    in this order (the commands of one boot of a job)."""
    m, nr = {}, 0
    for t in tests:
        for b in t["befehle"]:
            nr += 1
            m[nr] = t["name"]
            if isinstance(b, tuple):
                nr += 1
                m[nr] = t["name"]
    return m


def marken_caps(zuordnung, gemessen=None):
    """-> {marker number: cap in cycles} from the measured times of the tests (kat.frist_fuer)."""
    g = kat.fristen_gemessen() if gemessen is None else gemessen
    return {nr: kat.frist_fuer(name, g) for nr, name in zuordnung.items()}


def marken_zyklen(text):
    """Cycles the debugger needed per marker, from its log: -> {marker number: (True, cycles) | (False, cycles)} (False = the cap ran out)."""
    aus, nr = {}, None
    for z in text.split("\n"):
        m = re.search(r'\(dbg\) gscreen "END(\d+)" \d+', z)
        if m:
            nr = int(m.group(1))
            continue
        if nr is None:
            continue
        m = re.search(r"screen matched after (\d+) cyc", z)
        if m:
            aus[nr] = (True, int(m.group(1)))
            nr = None
            continue
        m = re.search(r"ran (\d+) cyc, screen NOT matched", z)
        if m:
            aus[nr] = (False, int(m.group(1)))
            nr = None
    return aus


def test_zyklen(zuordnung, zyklen):
    """-> {test name: longest marker time in cycles} of the markers that matched."""
    r = {}
    for nr, (ok, c) in zyklen.items():
        if ok and nr in zuordnung:
            r[zuordnung[nr]] = max(r.get(zuordnung[nr], 0), c)
    return r


def haenger_bericht(h, zuordnung, boot):
    """Record of a hang (cpa_lauf.lauf_ueberwacht) -> {"test", "marker", "cap", "grund", "boot", "muster"} for job.json."""
    m = re.fullmatch(r"END(\d+)", h["muster"] or "")
    nr = int(m.group(1)) if m else None
    return {"test": zuordnung.get(nr) if nr else None, "marker": nr, "cap": h["cap"], "grund": h["grund"], "boot": boot, "muster": h["muster"]}


class Patch:
    """Context: patches cpa_lauf (vorspann, skript, and for the second boot _disks) for one boot; restored on exit."""

    def __init__(self, wurzel_img, wurzel_fmt, wpa, wurzel, evict, kopie_von=None, caps=None, kern=None, platte=False):
        self.platte = platte   # plan 71 T1: root, /usr, /tmp on the hard disk (kregress_platte)
        self.args = (wurzel_img, wurzel_fmt, wpa, wurzel, evict, kopie_von)
        self.caps = caps or {}
        self.kern = kern       # kernel image: the disk mailbox lies elsewhere in the original kernel (seg0karte.postfach)

    def __enter__(self):
        import cpa_lauf
        wimg, wfmt, wpa, wurzel, evict, kopie_von = self.args
        self.cl = cpa_lauf
        self.orig = (cpa_lauf.vorspann, cpa_lauf.skript, cpa_lauf._disks)
        ov, os_, od = self.orig

        def vorspann(a):
            z = ov(a) + ["screen"]        # one `screen` right after the login prompt: the boot message is on it
            if wimg:
                k = z.index("mount C %s/root.hfe" % a)
                z[k] = ("mount C %s %s" % (wimg, wfmt)).strip()
            if wpa:
                z[z.index("keys r"):z.index("keys r")] = [seg0karte.wpa_postfach(kern)]
            return z

        caps = self.caps
        kern = self.kern
        platte = self.platte

        def skript(*a, **k):
            t, nr = os_(*a, **k)
            t = skript_flicken(t, wurzel, evict)
            if platte:
                t = kregress_platte.skript(t)
            # per-command deadline (plan 60 R6): the cap of the marker `gscreen "END<n>"` instead of the one cap for all
            t = re.sub(r'(?m)^(gscreen "END(\d+)") \d+$', lambda m: "%s %d" % (m.group(1), caps[int(m.group(2))]) if int(m.group(2)) in caps else m.group(0), t)
            return t, nr

        cpa_lauf.vorspann, cpa_lauf.skript = vorspann, skript
        if kopie_von:
            def disks(arbeit, disketten, befehle, ausfuehrbar):
                # second boot: the floppy images of the first boot (copies), unchanged except what the guest wrote
                for n in sorted(os.listdir(kopie_von)):
                    if n.endswith(".hfe") and n != "boot4.hfe":
                        shutil.copyfile(os.path.join(kopie_von, n), os.path.join(arbeit, n))
                return os.path.join(arbeit, "tmp.hfe")
            cpa_lauf._disks = disks
        if platte:
            holen = cpa_lauf._disks

            def mit_platte(arbeit, *a):
                tmp = holen(arbeit, *a)
                kregress_platte.bild_bauen(arbeit)
                return tmp
            cpa_lauf._disks = mit_platte
        return self

    def __exit__(self, *a):
        self.cl.vorspann, self.cl.skript, self.cl._disks = self.orig


def ist_plus(kern):
    """A mutos-plus kernel carries its identification string at 023E (m8kc.h M8KID); only those take a root on the hard disk."""
    return kern[0x23E:0x249] == b"MUTOS-PLUS "


def wurzel_bild(wurzel, arbeit):
    """-> (image path or None, mount format, loader table bytes or None) of the root disk type."""
    import gast_as
    if wurzel == 1:
        return None, "", None
    if wurzel == 2:
        img = os.path.join(arbeit, "disk_root.hfe")
        shutil.copyfile(gast_as.disk("a5120_mutos8000_root_8x512.hfe"), img)
        return img, "", konfig((1, 1, 2, 1))
    import bau_wurzel_wega as wega
    import emu
    img = wega.bauen(emu.mutos_disk(wega.QUELLE), os.path.join(arbeit, "wurzel.img"), ausgabe=lambda *a: None)
    return img, "ds80_9x512", konfig((1, 1, 3, 1))


def lauf_job(job, tests, kern, arbeit, host):
    """Run the tests of one job.  -> ({result file: bytes|None}, wall clock seconds).  Also writes <arbeit>/ergebnis/* and <arbeit>/job.json."""
    import cpa_disk
    import cpa_lauf
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    cfg = kat.JOBS[job]
    t1 = [t for t in tests if t["boot"] == 1]
    t2 = [t for t in tests if t["boot"] == 2]
    quellen = bereitstellen(arbeit, tests)
    for n in cfg.get("auffuellen", ()):
        quellen.setdefault(n, b"")
    ausfuehrbar = [n for n in quellen if not re.search(r"\.[chs]$", n)]
    befehle, namen, evict = befehle_uebersetzen([b for t in t1 for b in t["befehle"]])
    disketten = [quellen] + [dict(platten_inhalt(n), **platten_programme(n, arbeit)) for n in namen[1:]]
    ausfuehrbar += [n for d in disketten[1:] for n in d if not re.search(r"\.[chs]$", n)]
    rueck = []
    for t in t1:
        rueck += [r for r in t["rueck"] if r not in rueck]
    wimg, wfmt, com = wurzel_bild(cfg["wurzel"], arbeit)
    medium = kat.medium(job, ist_plus(kern))
    platte = medium == "platte"
    if platte:
        assert cfg["wurzel"] == 1, "job %s: only a type 1 root can be copied to the hard disk" % job
        com = kregress_platte.konfig(konfig((1, 1, 1, 1)))
    d1 = os.path.join(arbeit, "boot")
    erg, ctx = {}, {"arbeit": arbeit, "wurzel": cfg["wurzel"], "wurzel_img": wimg, "job": job, "dirs": [d1], "log2": None, "platte": platte}

    def nur_platte(d):          # arguments of cpa_lauf.lauf for a session on the hard disk
        return {"gide": os.path.join(d, kregress_platte.START), "nachher": kregress_platte.zurueckschreiben} if platte else {}
    t0 = time.time()
    boot = cpa_disk.bootdiskette(arbeit, kernel=kern, com=com)
    aus = {}
    z1 = marken_zuordnung(t1)
    gem = kat.fristen_gemessen(medium)
    with Patch(wimg, wfmt, cfg["wpa"], cfg["wurzel"], evict, caps=marken_caps(z1, gem), kern=kern, platte=platte):
        erg.update(cpa_lauf.lauf(d1, disketten, befehle, rueck, boot_hfe=boot, ausfuehrbar=ausfuehrbar, frist=FRIST, ausgabe=aus, schirm=True,
                                 wanduhr=cfg["wanduhr"], haenger=True, **nur_platte(d1)))
    ctx["log"] = aus["log"]
    ctx["platten"] = namen
    print("job %s boot 1: %.0f s, log %s" % (job, aus["dauer"], aus["log"]), flush=True)
    zyk = test_zyklen(z1, marken_zyklen(open(aus["log"], errors="replace").read()))
    haenger = None
    if aus["haenger"]:
        haenger = haenger_bericht(aus["haenger"], z1, 1)
        print("job %s: HANG at %s (marker %s, cap %s cycles, %s); the job ends here" % (job, haenger["test"] or haenger["muster"], haenger["marker"],
                                                                                         haenger["cap"], haenger["grund"]), flush=True)
    if t2 and not haenger:
        d2 = os.path.join(arbeit, "boot2")
        b2, _, _ = befehle_uebersetzen([b for t in t2 for b in t["befehle"]])
        assert not any(isinstance(b, tuple) for b in b2), "no floppy change in the second boot"
        rueck2 = []
        for t in t2:
            rueck2 += [r for r in t["rueck"] if r not in rueck2]
        boot2 = cpa_disk.bootdiskette(os.path.join(arbeit, "b2"), kernel=kern, com=com)
        aus2 = {}
        z2 = marken_zuordnung(t2)
        with Patch(wimg, wfmt, cfg["wpa"], cfg["wurzel"], [], kopie_von=d1, caps=marken_caps(z2, gem), kern=kern, platte=platte):
            erg.update(cpa_lauf.lauf(d2, [{}], b2, rueck2, boot_hfe=boot2, frist=FRIST, ausgabe=aus2, schirm=True, wanduhr=cfg["wanduhr"],
                                     haenger=True, **nur_platte(d2)))
        ctx["log2"] = aus2["log"]
        ctx["dirs"].append(d2)
        print("job %s boot 2: %.0f s, log %s" % (job, aus2["dauer"], aus2["log"]), flush=True)
        zyk.update(test_zyklen(z2, marken_zyklen(open(aus2["log"], errors="replace").read())))
        if aus2["haenger"]:
            haenger = haenger_bericht(aus2["haenger"], z2, 2)
            print("job %s: HANG at %s (marker %s, cap %s cycles, %s)" % (job, haenger["test"] or haenger["muster"], haenger["marker"], haenger["cap"],
                                                                         haenger["grund"]), flush=True)
    for t in tests:
        if t["host"] and not haenger:
            erg[t["name"]] = host[t["host"]](ctx, t)
    dauer = time.time() - t0
    ed = os.path.join(arbeit, "ergebnis")
    shutil.rmtree(ed, ignore_errors=True)
    os.makedirs(ed)
    for k, v in erg.items():
        if v is not None:
            open(os.path.join(ed, k), "wb").write(v)
    json.dump({"job": job, "medium": medium, "dauer_s": round(dauer, 1), "tests": [t["name"] for t in tests], "zyklen": zyk, "haenger": haenger},
              open(os.path.join(arbeit, "job.json"), "w"), indent=1)
    return erg, dauer, haenger


def lies_ergebnis(arbeit, tests):
    """The result files of a finished job (<arbeit>/ergebnis) -> {name: bytes|None}."""
    ed = os.path.join(arbeit, "ergebnis")
    erg = {}
    for t in tests:
        for r in t["rueck"] + [t["name"]]:
            pf = os.path.join(ed, r)
            erg[r] = open(pf, "rb").read() if os.path.isfile(pf) else None
    return erg


def jobs_von(tests):
    """-> [(job name, tests)] in start order."""
    reihe = [j for j in kat.JOB_REIHE if any(t["job"] == j for t in tests)]
    return [(j, [t for t in tests if t["job"] == j]) for j in reihe]


def plan(items, max_gleichzeitig=4):
    """Run commands side by side (at most `max_gleichzeitig` processes; each emulator run is one process).  items = ordered list of dicts
    {"name", "argv" (list, or a function that returns it when the item starts, or None = cannot start), "deps" (names that must have finished),
     "limit" (wall clock seconds, None = no limit), "log" (file for stdout/stderr)}.  The first item in the list whose dependencies are done and
    for which a slot is free starts next.  A process that exceeds its limit is killed (its own process group) and counts as exit 124.
    -> {name: (exit code, wall clock seconds)}; exit 4 = could not start (argv None)."""
    laufend, rest, fertig = {}, list(items), {}
    while rest or laufend:
        for it in list(rest):
            if len(laufend) >= max_gleichzeitig:
                break
            if not all(d in fertig for d in it["deps"]):
                continue
            rest.remove(it)
            argv = it["argv"]() if callable(it["argv"]) else it["argv"]
            if argv is None:
                fertig[it["name"]] = (4, 0.0)
                print("%s cannot start (input missing)" % it["name"], flush=True)
                continue
            os.makedirs(os.path.dirname(it["log"]), exist_ok=True)
            lf = open(it["log"], "w")
            p = subprocess.Popen(argv, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
            print("%s started (pid %d), log %s" % (it["name"], p.pid, it["log"]), flush=True)
            laufend[it["name"]] = (p, time.time(), lf, it.get("limit"))
        if not laufend and rest and not any(all(d in fertig for d in it["deps"]) for it in rest):
            raise RuntimeError("items wait for dependencies that never run: %s" % [it["name"] for it in rest])
        for n in list(laufend):
            p, t0, lf, limit = laufend[n]
            try:
                rc = p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                if not (limit and time.time() - t0 > limit):
                    continue
                try:
                    os.killpg(p.pid, signal.SIGKILL)      # our own process group
                except ProcessLookupError:
                    pass
                p.wait()
                rc = 124
                print("%s: wall clock limit of %d s reached, killed" % (n, limit), flush=True)
            lf.close()
            fertig[n] = (rc, time.time() - t0)
            print("%s finished: exit %d, %.0f s" % (n, rc, fertig[n][1]), flush=True)
            del laufend[n]
    return fertig


def job_item(name, job, kernel_arg, jd, tests, deps=(), kernel_datei=None):
    """Plan item of one guest session (`kregress.py job`).  kernel_arg: argument of --kernel, or a function (called at the start) that returns it or
    None (kernel not built).  The wall clock limit is twice the job's own limit of one boot plus the set-up."""
    kr = os.path.join(HIER, "kregress.py")

    def argv():
        k = kernel_arg() if callable(kernel_arg) else kernel_arg
        if k is None:
            return None
        return [sys.executable, "-I", kr, "job", "--job", job, "--kernel", k, "--arbeit", jd, "--tests", ",".join(t["name"] for t in tests)]
    return {"name": name, "argv": argv, "deps": list(deps), "limit": 2 * kat.JOBS[job]["wanduhr"] + 600, "log": os.path.join(jd, "job.log")}


def parallel(jobs, kernel_arg, arbeit, max_gleichzeitig=4):
    """Start `kregress.py job` for each (job, tests) of `jobs` (at most `max_gleichzeitig` at once); extern jobs (BAU, LAST) run their command.
    -> {job: (exit code, wall clock seconds)}."""
    items = []
    for j, tests in jobs:
        jd = os.path.join(arbeit, j)
        if kat.JOBS[j].get("extern"):
            items.append(extern_item(j, kernel_arg, jd))
        else:
            items.append(job_item(j, j, kernel_arg, jd, tests))
    return plan(items, max_gleichzeitig)


# ---- stage 3: BAU and LAST run as commands (extern jobs) ---------------------------------------------------------------------------

def erg_namen(job):
    """Programs of userspace/ergaenzung that the extern job `job` (ergA, ergB) tests."""
    sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
    import erg
    return kat.erg_teilung(erg.programme())[job]


# The hard disk build refuses MUTOS_USR_DISK (compiler profile); a stage 3 run on an EM1024 kernel sets it for the job xcc (c2 of mutos-plus).
GASTBAU = ["env", "-u", "MUTOS_USR_DISK", "-u", "MUTOS_USR_C2", sys.executable, "-I", os.path.join(HIER, "gastbau.py")]


def extern_argv(job, kernel_arg, jd, ziel="em256"):
    """Command of an extern job.  BAU: the self-build fixpoint (gastbau.py fixpunkt, called, not copied); LAST: tools/plus/kregress_last.py.
    ziel "em1024" (plan 61): the fixpoint of the EM1024 kernel, LAST on the board with the mapper."""
    py = [sys.executable, "-I"]
    if job == "bau":
        return GASTBAU + ["fixpunkt", "--arbeit", os.path.join(jd, "fix")] + (["--ziel", ziel] if ziel != "em256" else [])
    last = py + [os.path.join(HIER, "kregress_last.py")]
    board = ["--em", kat.BOARD_EM1024] if ziel == "em1024" else []
    if job == "xcc":
        return last + ["xcc", "--kernel", kernel_arg, "--arbeit", os.path.join(jd, "last")] + board
    return last + ["erg", "--kernel", kernel_arg, "--arbeit", os.path.join(jd, "last")] + board + erg_namen(job)


def extern_item(job, kernel_arg, jd, ziel="em256"):
    return {"name": job, "argv": lambda: extern_argv(job, kernel_arg, jd, ziel), "deps": [], "limit": kat.JOBS[job]["wanduhr"], "log": os.path.join(jd, "job.log")}


def extern_ergebnis(job, jd, kern_sha, rc):
    """Result text (bytes) of an extern job from its log <jd>/job.log; the rules `bau` and `last` of kregress.py judge it.
    BAU: lines `fixpunkt: ja|NEIN`, `k1_sha256`, `kandidat_sha256`.  LAST: the `RESULT` and `LAST` lines of kregress_last.py and `expected: N`."""
    pf = os.path.join(jd, "job.log")
    text = open(pf, errors="replace").read() if os.path.isfile(pf) else ""
    z = []
    if job == "bau":
        m = re.search(r"^FIXPUNKT: (\w+)", text, re.M)
        k1 = re.search(r"^K1 sha256 ([0-9a-f]{64})", text, re.M)
        z = ["fixpunkt: %s" % (m.group(1) if m else "(no result)"), "k1_sha256: %s" % (k1.group(1) if k1 else "-"), "kandidat_sha256: %s" % kern_sha]
    else:
        z = [x for x in text.split("\n") if x.startswith(("RESULT ", "LAST "))]
        if job == "xcc":
            import kregress_last
            z.append("expected: %d" % len(kregress_last.XCC_TEIL))
        else:
            z.append("expected: %d" % len(erg_namen(job)))
    z.append("exit: %d" % rc)
    return ("\n".join(z) + "\n").encode()
