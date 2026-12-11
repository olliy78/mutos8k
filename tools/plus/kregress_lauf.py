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
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "disks"))
import kregress_katalog as kat  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
FERTIG_DIR = os.path.join(WURZEL, "userspace", "kregress", "fertig")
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
    pool["swl.c"] = swap_last.SWL_C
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
            d[pf] = open(os.path.join(WURZEL, rel), "rb").read()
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


class Patch:
    """Context: patches cpa_lauf (vorspann, skript, and for the second boot _disks) for one boot; restored on exit."""

    def __init__(self, wurzel_img, wurzel_fmt, wpa, wurzel, evict, kopie_von=None):
        self.args = (wurzel_img, wurzel_fmt, wpa, wurzel, evict, kopie_von)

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
                z[z.index("keys r"):z.index("keys r")] = ["wpa em:D532..D53F"]
            return z

        def skript(*a, **k):
            t, nr = os_(*a, **k)
            return skript_flicken(t, wurzel, evict), nr

        cpa_lauf.vorspann, cpa_lauf.skript = vorspann, skript
        if kopie_von:
            def disks(arbeit, disketten, befehle, ausfuehrbar):
                # second boot: the floppy images of the first boot (copies), unchanged except what the guest wrote
                for n in sorted(os.listdir(kopie_von)):
                    if n.endswith(".hfe") and n != "boot4.hfe":
                        shutil.copyfile(os.path.join(kopie_von, n), os.path.join(arbeit, n))
                return os.path.join(arbeit, "tmp.hfe")
            cpa_lauf._disks = disks
        return self

    def __exit__(self, *a):
        self.cl.vorspann, self.cl.skript, self.cl._disks = self.orig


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
    ausfuehrbar = [n for n in quellen if not re.search(r"\.[chs]$", n)]
    befehle, namen, evict = befehle_uebersetzen([b for t in t1 for b in t["befehle"]])
    disketten = [quellen] + [dict(platten_inhalt(n), **platten_programme(n, arbeit)) for n in namen[1:]]
    ausfuehrbar += [n for d in disketten[1:] for n in d if not re.search(r"\.[chs]$", n)]
    rueck = []
    for t in t1:
        rueck += [r for r in t["rueck"] if r not in rueck]
    wimg, wfmt, com = wurzel_bild(cfg["wurzel"], arbeit)
    d1 = os.path.join(arbeit, "boot")
    erg, ctx = {}, {"arbeit": arbeit, "wurzel": cfg["wurzel"], "wurzel_img": wimg, "job": job, "dirs": [d1], "log2": None}
    t0 = time.time()
    boot = cpa_disk.bootdiskette(arbeit, kernel=kern, com=com)
    aus = {}
    with Patch(wimg, wfmt, cfg["wpa"], cfg["wurzel"], evict):
        erg.update(cpa_lauf.lauf(d1, disketten, befehle, rueck, boot_hfe=boot, ausfuehrbar=ausfuehrbar, frist=FRIST, ausgabe=aus, schirm=True,
                                 wanduhr=cfg["wanduhr"]))
    ctx["log"] = aus["log"]
    ctx["platten"] = namen
    print("job %s boot 1: %.0f s, log %s" % (job, aus["dauer"], aus["log"]), flush=True)
    if t2:
        d2 = os.path.join(arbeit, "boot2")
        b2, _, _ = befehle_uebersetzen([b for t in t2 for b in t["befehle"]])
        assert not any(isinstance(b, tuple) for b in b2), "no floppy change in the second boot"
        rueck2 = []
        for t in t2:
            rueck2 += [r for r in t["rueck"] if r not in rueck2]
        boot2 = cpa_disk.bootdiskette(os.path.join(arbeit, "b2"), kernel=kern, com=com)
        aus2 = {}
        with Patch(wimg, wfmt, cfg["wpa"], cfg["wurzel"], [], kopie_von=d1):
            erg.update(cpa_lauf.lauf(d2, [{}], b2, rueck2, boot_hfe=boot2, frist=FRIST, ausgabe=aus2, schirm=True, wanduhr=cfg["wanduhr"]))
        ctx["log2"] = aus2["log"]
        ctx["dirs"].append(d2)
        print("job %s boot 2: %.0f s, log %s" % (job, aus2["dauer"], aus2["log"]), flush=True)
    for t in tests:
        if t["host"]:
            erg[t["name"]] = host[t["host"]](ctx, t)
    dauer = time.time() - t0
    ed = os.path.join(arbeit, "ergebnis")
    shutil.rmtree(ed, ignore_errors=True)
    os.makedirs(ed)
    for k, v in erg.items():
        if v is not None:
            open(os.path.join(ed, k), "wb").write(v)
    json.dump({"job": job, "dauer_s": round(dauer, 1), "tests": [t["name"] for t in tests]}, open(os.path.join(arbeit, "job.json"), "w"))
    return erg, dauer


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


def parallel(jobs, kernel_arg, arbeit, max_gleichzeitig=4):
    """Start `kregress.py job` for each job (at most `max_gleichzeitig` at once).  -> {job: (exit code, wall clock seconds)}."""
    kr = os.path.join(HIER, "kregress.py")
    laufend, rest, fertig = {}, list(jobs), {}
    while rest or laufend:
        while rest and len(laufend) < max_gleichzeitig:
            j, tests = rest.pop(0)
            jd = os.path.join(arbeit, j)
            os.makedirs(jd, exist_ok=True)
            lf = open(os.path.join(jd, "job.log"), "w")
            p = subprocess.Popen([sys.executable, "-I", kr, "job", "--job", j, "--kernel", kernel_arg, "--arbeit", jd,
                                  "--tests", ",".join(t["name"] for t in tests)], stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            print("job %s started (pid %d, %d tests), log %s" % (j, p.pid, len(tests), lf.name), flush=True)
            laufend[j] = (p, time.time(), lf)
        for j in list(laufend):
            p, t0, lf = laufend[j]
            try:
                rc = p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                continue
            lf.close()
            fertig[j] = (rc, time.time() - t0)
            print("job %s finished: exit %d, %.0f s" % (j, rc, fertig[j][1]), flush=True)
            del laufend[j]
    return fertig
