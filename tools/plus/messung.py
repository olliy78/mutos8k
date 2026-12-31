#!/usr/bin/env python3
"""Plan 61 M1: measurement frame and baseline (load profiles L1..L6, mutos-plus only, no kernel change).

  python3 -I tools/plus/messung.py lauf --konfig C1 --profil L2,L3 --arbeit DIR [--wdh 2] [--em em256] [--kernel F]
  python3 -I tools/plus/messung.py bericht FILE.json ... [--json ALL.json]

Configurations: C0 = original kernel, root on floppy; C1 = plus kernel, root on floppy; C1P = plus kernel, root and swap on the
GIDE hard disk.
Plan 61 T7: C2/C3 = EM1024 kernel with NBUF 20 / 48 on em1024+mapper, N32/N56 = further NBUF values (suffix P = hard disk); the
kernel file is given with --kernel (built with gastbau.py --ziel em1024 [--param NBUF=n]).  Table sizes and counters of an EM1024
kernel are read from its export table (em1024.md 7.4).  Every run is one emulator session (boot over CP/A, one load, quit), so no run sees the buffer cache of another.
--ersatz TARGET=FILE[:MODE] (repeatable, plan 68 M7a) replaces a program of the disks, e.g. bin/sh=sh.e810 (mode default 0755, 1755
keeps the text on the swap device); on floppies only targets of the root and usr disks.  On the hard disk the record gets
"dateilesen": read requests of the window per program file, split into its text and the rest, with the time they took.

What is measured (everything on the host, no kernel change):
  * MACHINE TIME = emulator cycles between two marker requests in the disk mailbox (a raw read of block 0 of the root unit,
    issued by `dd` before and after the load and `sync`); never wall clock.  The guest `time` of the load is recorded as well.
    NOTE: the checked-in `time` converts clock ticks with 60 Hz, MUTOS has 50 Hz: its real value is right, user/sys are
    multiplied by 60/50 here.
  * disk requests of the U8001 (write watch on the mailbox: E838 plus kernel, D532 original kernel, from seg0karte), split
    into file system / swap (block number against swplo of the configuration) / raw transfers, per unit, read and write;
  * high water marks of the proc, inode and file tables, sampled by dumping kernel memory while the guest is stopped (does
    not take machine time; the table addresses come from the kernel's pointer table at 023C, as ps and pstat use it);
  * kernel messages on the screen (table overflow, out of swap, panic).
Repetition k starts the load after k * VERSATZ additional idle cycles: the emulator is deterministic, so only a different
start position (disk rotation, clock phase) can show a spread.

Exit 0 = all loads ran (a limit reached by L3/L6 is a result, not an error), 1 = a load failed, 77 = emulator missing.
"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
os.environ["MUTOS_SYSTEM"] = "plus"
import pfade  # noqa: E402,F401
import argparse
import collections
import hashlib
import json
import re
import shutil
import subprocess
import threading
import time

HIER = os.path.dirname(os.path.abspath(__file__))
for _p in (HIER, os.path.dirname(HIER), os.path.join(os.path.dirname(HIER), "disks"), os.path.join(os.path.dirname(HIER), "kernel")):
    sys.path.insert(0, _p)
import seg0karte  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
PLUS_KERNEL = os.path.join(WURZEL, "mutos-plus", "disks", "gebaut", "mutos_1216.plus-p11")
ZEILE = 250                        # typed lines stay below the line limit of the guest tty (CANBSIZ 256)
HZ = 2457600                       # machine cycles per second (c-cyc of k1520dbg)
VORLAUF = 5_000_000                # idle cycles before the load is typed
VERSATZ = 1_234_567                # additional idle cycles per repetition
FENSTER = 2                        # number of marker requests that delimit the measured window
# (swplo, nswap) per root: floppy = conf.c, hard disk = swapcfg() in kernel/c/rk.c
SWAP_DISKETTE = {"unit": 2, "swplo": 250, "nswap": 244}
SWAP_PLATTE = {"unit": 4, "swplo": 13952, "nswap": 2048}
KONFIG = {"C0": {"kernel": "original", "wurzel": "diskette"},
          "C1": {"kernel": "plus", "wurzel": "diskette"},
          "C1P": {"kernel": "plus", "wurzel": "platte"}}
for _k in ("C2", "C3", "N32", "N56"):               # plan 61 T7: EM1024 kernels, the file comes with --kernel
    KONFIG[_k] = {"kernel": "em1024", "wurzel": "diskette", "em": "em1024+mapper"}
    KONFIG[_k + "P"] = {"kernel": "em1024", "wurzel": "platte", "em": "em1024+mapper"}
ZAEHLER = ("bread", "bhit", "dwrite", "swout", "swin")        # long kcnt[] of the EM1024 kernel
# entry sizes of the tables (kernel/h/proc.h, inode.h, file.h), number of entries (param.h), index in the pointer table (ps.c)
TABELLEN = {"proc": {"bytes": 28, "n": 30, "nl": 0, "belegt": 0},        # p_stat != 0
            "inode": {"bytes": 74, "n": 50, "nl": 18, "belegt": 1},      # i_count != 0
            "file": {"bytes": 8, "n": 50, "nl": 1, "belegt": 1}}         # f_count != 0
# "swap space": the panic line reaches the screen only partly ("...ap space")
PANIK = re.compile(r"panic|of swap|swap space|ap space", re.I)
MELDUNGEN = re.compile(r"panic|of swap|ap space|no file|table overflow|no space|no proc|try again|no more proc|cannot fork|"
                       r"not enough|no memory|too big|err on dev", re.I)
STILLSTAND = 1_500_000_000           # cycles without a disk request and without a change on the screen = the guest hangs
PROFILE = ("L0", "L1", "L2", "L3", "L4", "L5", "L6")
L3_N = (2, 4, 8, 12)
L6_N = (2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 28)


class Fehler(Exception):
    pass


# ------------------------------------------------------------------------------------------------ mailbox requests

WP = re.compile(r"\[wp16\] [c+](\d+)\s+WR\s.*?em:0?([0-9A-F]{4,5})\)?=([0-9A-F]{2})(.*)$")


class Postfach:
    """Collects the disk requests from the write watch lines on the mailbox (struct rkmbx, kernel/h/mbx.h).  rkstart writes
    mb_dir (+2) last; a format request rewrites mb_blk afterwards, so a request is closed by the next mb_cmd or by ende()."""

    def __init__(self, basis):
        self.basis, self.b, self.offen, self.anfragen = basis, bytearray(14), None, []
        self.fertig = None               # cycle of the first status write of the U880: the request is done

    def zeile(self, z):
        m = WP.search(z)
        if not m:
            return
        if "U8001" not in m.group(4):                # the U880 writes the status byte: not a request
            if self.offen is not None and self.fertig is None and int(m.group(2), 16) - self.basis == 3:
                self.fertig = int(m.group(1))
            return
        off = int(m.group(2), 16) - self.basis
        if not 0 <= off < 14:
            return
        if off == 0:
            self.ende()
        self.b[off] = int(m.group(3), 16)
        if off == 2:
            self.offen = int(m.group(1))

    def ende(self):
        if self.offen is None:
            return
        b = self.b
        self.anfragen.append({"takt": self.offen, "unit": b[1], "dir": b[2], "seg": b[4] << 8 | b[5], "cnt": b[8] << 8 | b[9],
                              "blk": int.from_bytes(bytes(b[10:14]), "big")})
        if self.fertig is not None:
            self.anfragen[-1]["fertig"] = self.fertig
        self.offen = self.fertig = None


def ist_marke(r, wurzel):
    """the marker: raw read (user segment) of block 0 of the root unit"""
    return r["unit"] == wurzel and r["blk"] == 0 and r["dir"] == 0 and r["cnt"] == 512 and r["seg"] != 0


def klasse(r, swap):
    """"swap" (block inside the swap area of the swap unit), "raw" (other transfers into a user segment: physio) or "fs"."""
    if r["dir"] == 2:
        return "format"
    if r["unit"] == swap["unit"] and swap["swplo"] <= r["blk"] < swap["swplo"] + swap["nswap"]:
        return "swap"
    return "raw" if r["seg"] else "fs"


def fenster(anfragen, wurzel):
    """-> (requests between the first and the second marker, start cycle, end cycle or None)"""
    marken = [i for i, r in enumerate(anfragen) if ist_marke(r, wurzel)]
    if not marken:
        return [], None, None
    if len(marken) < FENSTER:
        return anfragen[marken[0] + 1:], anfragen[marken[0]]["takt"], None
    return anfragen[marken[0] + 1:marken[1]], anfragen[marken[0]]["takt"], anfragen[marken[1]]["takt"]


def zaehlen(anfragen, swap):
    """-> {"klassen": {class: {"lesen"|"schreiben": [requests, blocks]}}, "einheiten": {unit: {...same directions}}}"""
    erg = {"klassen": {}, "einheiten": {}}
    for k in ("fs", "swap", "raw"):
        erg["klassen"][k] = {"lesen": [0, 0], "schreiben": [0, 0]}
    for r in anfragen:
        richtung = "lesen" if r["dir"] == 0 else "schreiben"
        bl = (r["cnt"] + 511) // 512
        for ziel, name in (("klassen", klasse(r, swap)), ("einheiten", str(r["unit"]))):
            z = erg[ziel].setdefault(name, {"lesen": [0, 0], "schreiben": [0, 0]})[richtung]
            z[0] += 1
            z[1] += bl
    return erg


# programs whose reads are attributed (plan 68 M7a)
LADBAR = ("bin/sh", "bin/ed", "v7/bin/vmake", "usr/bin/cc", "usr/lib/cpp", "usr/lib/c0", "usr/lib/c1", "usr/lib/c2", "usr/bin/as",
          "usr/bin/ld", "bin/cat", "bin/ls", "bin/cp", "bin/rm", "bin/echo", "usr/lib/libc.a", "usr/lib/crt0.o")


def dateikarte(fs, pfade_=LADBAR):
    """-> {block: (path, "text"|"rest")} of the program files of the file system `fs` (a block with text bytes counts as text)"""
    baum, aus = fs.walk(), {}
    for p in pfade_:
        nr = baum.get("/" + p)
        if not nr:
            continue
        daten, ind = fs.blocks(nr)
        kopf = fs.block(daten[0])[:4] if daten else b""
        text = 16 + int.from_bytes(kopf[2:4], "big") if kopf[:1] == b"\xe8" else 0
        for i, b in enumerate(daten):
            aus[b] = (p, "text" if i * 512 < text else "rest")
        for b in ind:
            aus[b] = (p, "rest")
    return aus


def dateilesen(anfragen, karte, unit):
    """read requests of `unit` per program file -> {path: {"text"|"rest": [requests, blocks, different blocks, cycles]}};
    cycles = from the request to the status of the U880"""
    aus, gesehen = {}, set()
    for r in anfragen:
        if r["unit"] != unit or r["dir"] != 0 or r["blk"] not in karte or r["seg"]:
            continue
        p, art = karte[r["blk"]]
        z = aus.setdefault(p, {}).setdefault(art, [0, 0, 0, 0])
        n = (r["cnt"] + 511) // 512
        z[0] += 1
        z[1] += n
        z[2] += sum(1 for b in range(r["blk"], r["blk"] + n) if b not in gesehen)
        gesehen.update(range(r["blk"], r["blk"] + n))
        z[3] += r.get("fertig", r["takt"]) - r["takt"]
    return aus


def ersatz_lesen(liste):
    """["bin/sh=FILE[:MODE]", ...] -> {target: (bytes, mode)}"""
    aus = {}
    for e in liste or []:
        ziel, _, datei = e.partition("=")
        modus = 0o755
        m = re.match(r"(.*):([0-7]{3,4})$", datei)
        if m:
            datei, modus = m.group(1), int(m.group(2), 8)
        if not datei:                      # "TARGET=": floppies only, remove the file (room for larger replacements)
            aus[ziel] = (None, 0)
            continue
        with open(datei, "rb") as f:
            aus[ziel] = (f.read(), modus)
    return aus


def ersatz_diskette(arbeit, ersatz):
    """put the replacements on the copies of the floppies (root: bin/, etc/; usr: usr/)"""
    import gast_as
    dt = gast_as.disktool()
    for ziel, (daten, modus) in sorted(ersatz.items(), key=lambda x: x[1][0] is not None):     # removals first
        bild, pf = ("usr.hfe", ziel[4:]) if ziel.startswith("usr/") else ("root.hfe", ziel)
        d = os.path.join(arbeit, "ersatz")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(os.path.join(d, os.path.dirname(pf)))
        if daten is not None:
            with open(os.path.join(d, pf), "wb") as f:
                f.write(daten)
        bild = os.path.join(arbeit, bild)
        gast_as._lauf([dt, "rm", bild, pf])
        if daten is None:
            continue
        for befehl in ([dt, "put", bild, d],            # the tree below d goes to the root of the disk
                       [dt, "attr", bild, pf, "--mode", "%04o" % modus, "--mtime", "536457600"]):
            rc, meldung = gast_as._lauf(befehl)
            if rc:
                raise Fehler("replacement %s does not go on the disk: %s" % (ziel, meldung.strip()))
    shutil.rmtree(os.path.join(arbeit, "ersatz"), ignore_errors=True)


def segmente(anfragen, swap):
    """memory segments (mb_seg) of the swap and raw transfers: {"swap_l": [...], "swap_s": [...], "raw_l": [...], "raw_s": [...]};
    l = read into that segment (swap in), s = written from it (swap out).  The u area goes through segment 0, on the EM1024
    kernel since plan 68 M1 through segment 14 (the u pages, no process segment)."""
    aus = {"%s_%s" % (k, r): set() for k in ("swap", "raw") for r in "ls"}
    for r in anfragen:
        k = klasse(r, swap)
        if k in ("swap", "raw") and r["seg"]:
            aus["%s_%s" % (k, "l" if r["dir"] == 0 else "s")].add(r["seg"])
    return {k: sorted(v) for k, v in aus.items()}


def belegt(dump, tabelle, n=None, breite=None):
    t = TABELLEN[tabelle]
    w = breite or t["bytes"]
    return sum(1 for i in range(t["n"] if n is None else n) if len(dump) >= (i + 1) * w and dump[i * w + t["belegt"]] != 0)


def dump_bytes(zeilen):
    """bytes of the lines of `d em:ADDR N`"""
    aus = bytearray()
    for z in zeilen:
        m = re.search(r"em:0[0-9A-F]{4}\s+((?:[0-9A-F]{2}\s+){1,16})", z)
        if m:
            aus += bytes.fromhex("".join(m.group(1).split()))
    return bytes(aus)


def fremde_zeilen(text):
    """lines of time.out that are not the times: messages of the shell of the load (fork failures and the like)"""
    return sorted({z.strip() for z in text.splitlines() if z.strip() and not re.match(r"(real|user|sys)\s", z)})


def zeit_parsen(text):
    """output of the guest `time` -> {"real": s, "user": s, "sys": s}; user/sys corrected from 60 Hz to the 50 Hz of MUTOS"""
    aus = {}
    for name, wert in re.findall(r"^(real|user|sys)\s+([\d:.]+)\s*$", text, re.M):
        s = 0.0
        for teil in wert.strip(":").split(":"):
            s = s * 60 + float(teil or 0)
        aus[name] = round(s if name == "real" else s * 60 / 50, 2)
    return aus


# ------------------------------------------------------------------------------------------------ load profiles

def _c(name, koerper):
    return "#include <stdio.h>\n\n/* %s: fixed source of the measurement, do not change (baseline) */\n%s" % (name, koerper)


P_WC = _c("wc", """main()
{
\tint c, inw;
\tlong nl, nw, nc;

\tnl = nw = nc = 0;
\tinw = 0;
\twhile ((c = getchar()) != EOF) {
\t\tnc++;
\t\tif (c == '\\n')
\t\t\tnl++;
\t\tif (c == ' ' || c == '\\t' || c == '\\n')
\t\t\tinw = 0;
\t\telse if (inw == 0) {
\t\t\tinw = 1;
\t\t\tnw++;
\t\t}
\t}
\tprintf("%ld %ld %ld\\n", nl, nw, nc);
}
""")
P_SORT = _c("sort", """#define N 200
int v[N];

main()
{
\tregister int i, j;
\tint t;

\tfor (i = 0; i < N; i++)
\t\tv[i] = (i * 37 + 11) % 101;
\tfor (i = 0; i < N - 1; i++)
\t\tfor (j = 0; j < N - 1 - i; j++)
\t\t\tif (v[j] > v[j+1]) {
\t\t\t\tt = v[j];
\t\t\t\tv[j] = v[j+1];
\t\t\t\tv[j+1] = t;
\t\t\t}
\tprintf("%d %d %d\\n", v[0], v[N/2], v[N-1]);
}
""")
P_PRIM = _c("prim", """char f[2000];

main()
{
\tregister int i, j;
\tint n;

\tn = 0;
\tfor (i = 2; i < 2000; i++)
\t\tif (f[i] == 0) {
\t\t\tn++;
\t\t\tfor (j = i + i; j < 2000; j += i)
\t\t\t\tf[j] = 1;
\t\t}
\tprintf("%d primes\\n", n);
}
""")
P_STR = _c("str", """struct w {
\tchar name[16];
\tint count;
} tab[32];
int used;

look(s)
char *s;
{
\tregister int i;

\tfor (i = 0; i < used; i++)
\t\tif (strcmp(tab[i].name, s) == 0)
\t\t\treturn(i);
\tstrcpy(tab[used].name, s);
\treturn(used++);
}

main()
{
\tstatic char *in[] = { "one", "two", "three", "one", "two", "one", 0 };
\tregister char **p;
\tregister int i;

\tfor (p = in; *p; p++) {
\t\ti = look(*p);
\t\ttab[i].count++;
\t}
\tfor (i = 0; i < used; i++)
\t\tprintf("%s %d\\n", tab[i].name, tab[i].count);
}
""")
PROGRAMME = {"wc.c": P_WC, "sort.c": P_SORT, "prim.c": P_PRIM, "str.c": P_STR}
SPIN = """char big[16384];

main()
{
\tregister int i, j;

\tfor (j = 0; j < 12; j++)
\t\tfor (i = 0; i < 16384; i++)
\t\t\tbig[i] += j;
\tif (big[0] == 66)
\t\twrite(1, "ok\\n", 3);
}
"""
TEXT = "".join("line %04d the quick brown fox jumps over the lazy dog\n" % i for i in range(600))


def profil(name, n=0):
    """-> {"dateien": {name on /mnt: content}, "vor": [shell lines before the window], "last": [measured shell lines],
    "nach": [lines after the window, they write /tmp/res], "erwartet": regex the result must match or None, "n": n,
    "direkt": True = the load is typed at the login shell, without `time` and without a script shell}.
    L3, L4 and L6 are "direkt": they run into the swap limit, and two more waiting processes (time and its shell) move it
    (measured: L4 on a floppy root stops with "out of swap space" inside `time sh`, and runs when typed)."""
    p = {"dateien": {}, "vor": [], "last": [], "nach": [], "erwartet": None, "n": n, "direkt": name in ("L3", "L4", "L6")}
    if name == "L0":                                     # empty load: the overhead of the frame itself
        p["last"] = [":"]
    elif name == "L2":
        p["dateien"] = dict(PROGRAMME)
        p["vor"] = ["cp /mnt/%s /tmp/%s" % (f, f) for f in sorted(PROGRAMME)]
        p["last"] = ["cc -O -o %s %s.c >>cc.log 2>&1" % (f[:-2], f[:-2]) for f in sorted(PROGRAMME)]
        p["nach"] = ["./prim >res", "./sort >>res", "./str >>res", "./wc <wc.c >>res"]
        p["erwartet"] = r"303 primes\n0 50 100\none 3\ntwo 2\nthree 1\n"
    elif name == "L3":
        p["dateien"] = {"sort.c": P_SORT}
        p["vor"] = ["cp /mnt/sort.c /tmp/s%d.c" % i for i in range(1, n + 1)]
        p["last"] = ["for i in %s; do cc -c s$i.c >cc$i.log 2>&1 & done" % " ".join(str(i) for i in range(1, n + 1)), "wait"]
        p["nach"] = [">res"] + ["ls s%d.o >>res" % i for i in range(1, n + 1)] + ["cat cc*.log >>res"]
        p["erwartet"] = "".join(r"s%d\.o\n" % i for i in range(1, n + 1))
    elif name == "L4":
        p["dateien"] = {"text": TEXT, "wc.c": P_WC}
        p["vor"] = ["cp /mnt/text /tmp/text", "cp /mnt/wc.c /tmp/wc.c", "cc -O -o mywc wc.c >cc.log 2>&1"]
        p["last"] = ["cat text|cat|cat|cat|./mywc >res"] + ["cat text|cat|cat|cat|./mywc >>res"] * 2
        p["erwartet"] = r"(600 \d+ %d\n){3}" % len(TEXT)
    elif name == "L5":
        p["dateien"] = {"small": "a small file\n"}
        p["vor"] = ["cp /mnt/small /tmp/small"]
        p["last"] = [">res", "for i in 1 2 3 4 5 6 7 8", "do", " for j in 1 2 3 4 5", " do", "  cat small >x", "  cp x y",
                     "  ls >z", "  rm y", "  sh -c 'echo $0 >>res' ok", " done", "done"]
        p["erwartet"] = r"(ok\n){40}"
    elif name == "L6":
        p["dateien"] = {"spin.c": SPIN}
        p["vor"] = ["cp /mnt/spin.c /tmp/spin.c", "cc -O -o spin spin.c >cc.log 2>&1"]
        # one result file per process: the V7 `>>` only seeks to the end at open, concurrent writers overwrite each other
        p["last"] = ["for i in %s; do ./spin >r$i & done" % " ".join(str(i) for i in range(1, n + 1)), "wait"]
        p["nach"] = [">res"] + ["cat r%d >>res" % i for i in range(1, n + 1)]
        p["erwartet"] = r"(ok\n){%d}" % n
    else:
        raise Fehler("unknown profile %s" % name)
    return p


def marke_befehl(wurzel, dd="dd"):
    """the marker: a raw read of block 0 of the root unit"""
    return dd + " if=/dev/rrk%d of=/dev/null count=1 2>/dev/null" % (SWAP_PLATTE if wurzel == "platte" else SWAP_DISKETTE)["unit"]


def skripte(p):
    """-> {"vor.sh": preparation, "last.sh": the measured load, "nach.sh": collects the result in res}"""
    return {"vor.sh": "\n".join(p["vor"] or [":"]) + "\n", "last.sh": "\n".join(p["last"]) + "\n",
            "nach.sh": "\n".join(p["nach"] or [":"]) + "\n"}


# ------------------------------------------------------------------------------------------------ the guest session

class Dbg:
    """k1520dbg driven interactively over its stdin; every command is closed by an unknown command as a sentinel."""
    ENDE = "unknown command 'zz'"

    def __init__(self, cmd, log, wanduhr):
        self.log = open(log, "w")
        self.postfach = None
        self.letzte = collections.deque(maxlen=60)
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace", cwd=os.path.dirname(os.path.abspath(log)))
        self.uhr = threading.Timer(wanduhr, self.p.kill)        # our own process only
        self.uhr.daemon = True
        self.uhr.start()

    def cmd(self, befehl):
        try:
            self.p.stdin.write(befehl + "\nzz\n")
            self.p.stdin.flush()
        except (BrokenPipeError, ValueError):
            raise Fehler("debugger is gone at %r:\n%s" % (befehl, "\n".join(self.letzte)))
        aus = []
        while True:
            z = self.p.stdout.readline()
            if not z:
                raise Fehler("debugger ended (wall clock limit?) at %r:\n%s" % (befehl, "\n".join(self.letzte)))
            z = z.rstrip("\n")
            if "[wp16]" in z:
                if self.postfach:
                    self.postfach.zeile(z)
                continue
            if self.ENDE in z:
                return aus
            aus.append(z)
            self.letzte.append(z)

    def wait(self, text, cap):
        """gscreen; -> True when matched"""
        aus = self.cmd('gscreen "%s" %d' % (text, cap))
        return not any("NOT matched" in z for z in aus)

    def muss(self, text, cap):
        if not self.wait(text, cap):
            raise Fehler("screen %r not reached:\n%s" % (text, self.schirm()))

    def schirm(self):
        return "\n".join(z[3:].rstrip().rstrip("|").rstrip() for z in self.cmd("screen") if z.startswith("  |"))

    def speicher(self, adr, n):
        return dump_bytes(self.cmd("d em:%04X %d" % (adr, n)))

    def schluss(self):
        try:
            self.p.stdin.write("q\n")
            self.p.stdin.close()
            self.p.communicate(timeout=120)
        except (BrokenPipeError, ValueError, subprocess.TimeoutExpired):
            self.p.kill()
            self.p.wait()
        self.uhr.cancel()
        self.log.write("\n".join(self.letzte) + "\n")
        self.log.close()


def takt_jetzt(dbg):
    t = re.findall(r"c-cyc=(\d+)", "\n".join(dbg.cmd("r")))
    return int(t[-1]) if t else 0


class Messen:
    """Samples tables and screen while the guest runs."""

    def __init__(self, dbg):
        self.dbg, self.max, self.meldungen, self.adr = dbg, {t: 0 for t in TABELLEN}, [], {}
        w = int.from_bytes(dbg.speicher(0x23C, 2), "big")
        nl = dbg.speicher(w + 2, 58)
        for t, d in TABELLEN.items():
            self.adr[t] = int.from_bytes(nl[2 * d["nl"]:2 * d["nl"] + 2], "big")
        if not all(self.adr.values()):
            raise Fehler("no table addresses at 023C: %r" % self.adr)
        # plan 61: the EM1024 kernel exports its table sizes and counters (cf_x8b8[0]); 0 or no such entry = EM256 / original
        self.anzahl = {t: d["n"] for t, d in TABELLEN.items()}
        self.kcnt = 0
        self.breite = {t: d["bytes"] for t, d in TABELLEN.items()}
        p = int.from_bytes(dbg.speicher(w + 2 + 2 * 22, 2), "big")
        if p:
            e = dbg.speicher(p, 20)
            ver = int.from_bytes(e[0:2], "big")
            if ver not in (0, 1, 2, 3, 4):
                raise Fehler("export table version %d unknown" % ver)    # never fall back to the defaults silently
            if ver:
                if ver >= 3:        # plan 68 M2: struct proc is longer, the table says how long
                    self.breite["proc"] = int.from_bytes(e[18:20], "big")
                for t, off in (("proc", 6), ("inode", 8), ("file", 10)):
                    self.anzahl[t] = int.from_bytes(e[off:off + 2], "big")
                self.kcnt = int.from_bytes(e[16:18], "big")

    def zaehler(self):
        """the kernel counters or {} (kernel without export table)"""
        if not self.kcnt:
            return {}
        d = self.dbg.speicher(self.kcnt, 4 * len(ZAEHLER))
        return {n: int.from_bytes(d[4 * i:4 * i + 4], "big") for i, n in enumerate(ZAEHLER)}

    def probe(self):
        for t, d in TABELLEN.items():
            n = self.anzahl[t]
            self.max[t] = max(self.max[t], belegt(self.dbg.speicher(self.adr[t], self.breite[t] * n), t, n, self.breite[t]))
        s = self.dbg.schirm()
        for z in s.splitlines():
            if MELDUNGEN.search(z) and z.strip() not in self.meldungen:
                self.meldungen.append(z.strip())
        return s

    def bis(self, text, frist, abstand):
        """run until `text` is on the screen -> "ok" | "panic" | "stillstand" | "frist"."""
        t0 = ruhe = takt_jetzt(self.dbg)
        zustand = None
        while True:
            fertig = self.dbg.wait(text, abstand)
            s = self.probe()
            if fertig:
                return "ok"
            if PANIK.search(s):
                return "panic"
            t = takt_jetzt(self.dbg)
            jetzt = (s, len(self.dbg.postfach.anfragen), self.dbg.postfach.offen)
            if jetzt != zustand:
                zustand, ruhe = jetzt, t
            if t - ruhe > STILLSTAND:
                return "stillstand"
            if t - t0 > frist:
                return "frist"


def _tasten(s):
    return "keys " + s.replace("\\", "\\\\").replace(" ", "\\s") + "\\r"


def _kernel_bytes(arbeit, konfig_kernel, datei):
    import cpa_disk
    if datei:
        with open(datei, "rb") as f:
            return f.read(), os.path.abspath(datei)
    if konfig_kernel == "original":
        return cpa_disk.original_kernel(arbeit), "original mutos_1216"
    with open(PLUS_KERNEL, "rb") as f:
        return f.read(), PLUS_KERNEL


def _cmd_programme(arbeit, namen):
    import gastbau
    return gastbau._cmd_programme(arbeit, namen)


def werkzeuge(arbeit):
    """programs a load needs on /mnt: the same files for every configuration"""
    aus = _cmd_programme(os.path.join(arbeit, "werkzeug"), ("dd", "cp", "rm", "echo", "ls", "cat"))   # own folder: L1 fetched dd already
    with open(pfade.pfad("userspace", "ergaenzung", "time", "fertig", "time.bin"), "rb") as f:
        aus["time"] = f.read()
    return aus


AUSFUEHRBAR = ("time", "dd", "cp", "rm", "echo", "ls", "cat", "make", "vmake", "cmp")


def schritte_profil(p, wurzel):
    """-> (source disks, steps, marker files for /tmp).  A step: ("sh", command line typed at the login shell, screen text),
    ("versatz",) = idle time of the repetition, or ("disk", number).  The load is typed directly at the login shell, so the
    only waiting processes besides it are that shell, `time` and the shell of last.sh."""
    disk = dict(p["dateien"])
    disk.update(skripte(p))
    dd = marke_befehl(wurzel)
    # length 0: the tty driver stops the output after a screen page until a key is typed (seriell.md 2.3 no. 2); the job
    # numbers of many background processes fill a page and the run would look like a hang
    schritte = [("sh", "stty length 0;sh /mnt/vor.sh;sync;cat /tmp/m1", "@@M1"), ("versatz",),
                ("sh", "%s;%s;sync;%s;cat /tmp/m2" % (dd, ";".join(p["last"]) if p["direkt"] else
                                                     "/mnt/time sh /mnt/last.sh 2>time.out", dd), "@@M2"),
                ("sh", "sh /mnt/nach.sh;sync;cat /tmp/m3", "@@M3")]
    if any(len(x[1]) > ZEILE for x in schritte if x[0] == "sh"):
        raise Fehler("typed line longer than %d characters" % ZEILE)
    return [disk], schritte, {"m%d" % i: "@@M%d\n" % i for i in (1, 2, 3)}


def schritte_l1(arbeit, wurzel):
    """kernel self build (the sources of the checked-out tree): floppy = three source disks as gastbau.py, hard disk = one
    makefile as gastbau.bauen_platte.  The make commands are typed at the login shell (gastbau.bau_befehle), without `time`
    and script shells: with those two extra processes the floppy build fails (bio.c, make "Error code 110")."""
    import gastbau
    disks, _ = gastbau.quellen(arbeit)
    if wurzel == "platte":
        disk = dict(disks[0])
        for d in disks[1:]:
            disk.update(d)
        dateien, _ = gastbau.platten_dateien(disks)
        disk = {p[4:]: t for p, t in dateien.items() if p.startswith("mnt/")}
        usr = {p: t for p, t in dateien.items() if not p.startswith("mnt/")}
        dd = marke_befehl(wurzel)
        befehl = "(cd /tmp;/mnt/%s -f /mnt/Makefile) >make.log 2>&1" % gastbau.MAKE
        schritte = [("versatz",), ("sh", "sync;%s;%s;sync;%s;cat /tmp/m1" % (dd, befehl, dd), "@@M1")]
        return [disk], schritte, {"m1": "@@M1\n"}, usr
    # the source disks of the build are nearly full, so `dd` goes on the /tmp disk (Gast, tmp_programme)
    dd = marke_befehl(wurzel, "/tmp/dd")
    schritte, marken = [("versatz",)], {}
    letzte = len(gastbau.MAKEDATEIEN) - 1
    for i, name in enumerate(gastbau.MAKEDATEIEN):
        marken["m%d" % (i + 1)] = "@@M%d\n" % (i + 1)
        if i:
            schritte.append(("disk", i))
            marken["u%d" % i] = "@@U%d\n" % i
        befehl = "(cd /tmp;/mnt/%s -f /mnt/%s) >make%d.log 2>&1" % (gastbau.MAKE, name, i + 1)
        if i == 0:
            befehl = "sync;%s;%s" % (dd, befehl)
        if i == letzte:
            befehl += ";sync;%s" % dd
        schritte.append(("sh", "cd /tmp;%s;cat m%d" % (befehl, i + 1), "@@M%d" % (i + 1)))
    return disks, schritte, marken, {}


class Gast:
    """one boot of a configuration: prepares the images in `arbeit`, boots, runs the steps, fetches /tmp files"""

    def __init__(self, arbeit, konfig, em, kernel, disks, marken, zusatz=None, tmp_programme=(), ersatz=None):
        """tmp_programme: tools that go on the /tmp disk instead of the source disks (floppy build L1)"""
        import cpa_disk
        import cpa_lauf
        import gast_as
        import gastlauf
        self.arbeit, self.wurzel = arbeit, KONFIG[konfig]["wurzel"]
        werkzeug = werkzeuge(arbeit)
        kern, self.kernelname = _kernel_bytes(arbeit, KONFIG[konfig]["kernel"], kernel)
        self.sha = hashlib.sha256(kern).hexdigest()
        self.postfach = seg0karte.postfach(kern)[0]
        im_tmp = {n: werkzeug[n] for n in tmp_programme}
        if not tmp_programme:
            disks = [dict(werkzeug, **d) for d in disks]
        self.disks = disks
        cmd = ["--em", em, "--rw", "--laderom", "ul4", "--gide=0xD0"]
        self.platte = os.path.join(arbeit, "platte.img.gz")
        if self.wurzel == "diskette":
            boot = cpa_disk.bootdiskette(arbeit, kernel=kern)
            for ziel, quelle in gast_as.PLATTEN.items():
                if ziel != "boot.hfe":
                    shutil.copyfile(gast_as.disk(quelle), os.path.join(arbeit, ziel))
            usr = os.environ.get("MUTOS_USR_DISK")          # L1: usr disk with xcc and c2xkopt
            if usr:
                shutil.copyfile(usr, os.path.join(arbeit, "usr.hfe"))
            ersatz_diskette(arbeit, ersatz or {})
            qa = os.path.join(arbeit, "qa")
            os.makedirs(qa, exist_ok=True)
            for n, t in marken.items():
                with open(os.path.join(qa, n), "w") as f:
                    f.write(t)
            self.tmp = os.path.join(arbeit, "tmp.hfe")
            gastlauf._create(self.tmp, 200)
            for n, t in im_tmp.items():
                with open(os.path.join(qa, n), "wb") as f:
                    f.write(t)
            gastlauf._put(self.tmp, [os.path.join(qa, n) for n in sorted(list(marken) + list(im_tmp))])
            for n in im_tmp:
                gast_as._lauf([gast_as.disktool(), "attr", self.tmp, n, "--mode", "0755"])
            for k, d in enumerate(disks):
                gastlauf.diskette_bauen(arbeit, k, d, set(), AUSFUEHRBAR)
            shutil.copyfile(cpa_lauf.cpa.GIDE_PLATTE, self.platte)
            self.vorspann = cpa_lauf.vorspann(arbeit)
            cmd += ["--gide-image", self.platte, "--laufwerke", cpa_disk.LAUFWERKE, boot]
        else:
            import bau_wurzel_platte as BAU
            import hdrun
            dateien = {"mnt/" + n: (t, 0o755 if n in AUSFUEHRBAR else 0o644) for n, t in disks[0].items() if not n.endswith(".fileinfo")}
            dateien.update({"tmp/" + n: (t, 0o644) for n, t in marken.items()})
            dateien.update({p: (t, 0o755) for p, t in (zusatz or {}).items()})
            dateien = {p: (d if isinstance(d, bytes) else d.encode("latin-1"), m) for p, (d, m) in dateien.items()}
            dateien.update({p: v for p, v in (ersatz or {}).items() if v[0] is not None})
            BAU.bauen(self.platte, hdrun.programm_cache(arbeit), zusatz=dateien, ausgabe=lambda *a: None)
            boot = hdrun.boot_disk(arbeit, self.sha and self._kerndatei(kern))
            self.vorspann = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "login:" 1800000000', "g 10000000"]
            cmd += ["--gide-image", self.platte, "--laufwerke", cpa_disk.LAUFWERKE, boot]
        from emu import binary
        self.cmd = [binary("k1520dbg")] + cmd

    def _kerndatei(self, kern):
        pf = os.path.join(self.arbeit, "MUTOS.SYS")
        with open(pf, "wb") as f:
            f.write(kern)
        return pf

    def lauf(self, schritte, versatz, frist, abstand, wanduhr):
        d = Dbg(self.cmd, os.path.join(self.arbeit, "lauf.log"), wanduhr)
        erg = {"ende": "ok"}
        try:
            for z in self.vorspann:
                if z.startswith("gscreen"):
                    m = re.match(r'gscreen "(.*)" (\d+)', z)
                    d.muss(m.group(1), int(m.group(2)))
                else:
                    d.cmd(z)
            if self.wurzel == "platte":
                for z in ("keys root\\r", "g 200000000", "keys sh\\r", "g 20000000"):
                    d.cmd(z)
                d.cmd(_tasten("PATH=/bin:/usr/bin:/mnt:.;export PATH;cd /tmp"))
                d.cmd("g 20000000")
            else:
                for z in ("keys root\\r", "g 100000000", _tasten("/etc/mount /dev/rk1 /usr"), "g 30000000",
                          _tasten("/etc/mount /dev/rk3 /mnt"), "g 30000000", _tasten("/etc/mount /dev/rk0 /tmp"), "g 30000000",
                          _tasten("PATH=/bin:/usr/bin:/mnt:.;export PATH;cd /tmp"), "g 30000000"):
                    d.cmd(z)
            d.postfach = Postfach(self.postfach)
            d.cmd("wp em:%04X..%04X" % (self.postfach, self.postfach + 13))
            mess = Messen(d)
            vorher = nachher = None
            for s in schritte:
                if s[0] == "disk":
                    d.cmd(_tasten("cd /;sync;/etc/umount /dev/rk3;cat /tmp/u%d" % s[1]))
                    d.muss("@@U%d" % s[1], 600_000_000)
                    d.cmd("eject D")
                    d.cmd("mount D %s/d%d.hfe" % (self.arbeit, s[1]))
                    d.cmd(_tasten("/etc/mount /dev/rk3 /mnt"))
                    d.cmd("g 30000000")
                    continue
                if s[0] == "versatz":
                    d.cmd("g %d" % (VORLAUF + versatz))
                    continue
                marke = "/dev/rrk" in s[1]          # a step with a marker request: counters before and after
                if marke and vorher is None:
                    vorher = mess.zaehler()
                d.cmd(_tasten(s[1]))
                erg["ende"] = mess.bis(s[2], frist, abstand)
                if marke:
                    nachher = mess.zaehler()
                if erg["ende"] != "ok":
                    erg["schirm"] = d.schirm()
                    break
            d.postfach.ende()
            # second sync + idle: with less the last delayed writes of the hard disk root did not reach the image
            d.cmd(_tasten("sync"))
            d.cmd("g 200000000")
            if self.wurzel == "platte":
                # the emulator writes a gzip disk image back only after a write pause AND 5 s of HOST time since the last write; an
                # idle guest runs through the pause faster than that, and the last results would be missing in the image
                time.sleep(6)
                d.cmd("g 5000000")
                time.sleep(6)
            erg.update(anfragen=d.postfach.anfragen, tabellen=mess.max, meldungen=mess.meldungen,
                       zaehler={k: nachher[k] - vorher[k] for k in nachher} if vorher and nachher else {})
        finally:
            d.schluss()
        return erg

    def holen(self, namen):
        """-> {name: bytes|None} from /tmp of the finished guest"""
        aus = {}
        if self.wurzel == "platte":
            import hdfs
            fs = hdfs.FS(self.platte, 1)
            baum = fs.walk()
            return {n: (fs.data(baum["/tmp/" + n]) if "/tmp/" + n in baum else None) for n in namen}
        import gast_as
        ziel = os.path.join(self.arbeit, "zurueck")
        shutil.rmtree(ziel, ignore_errors=True)
        os.makedirs(ziel)
        for n in namen:
            gast_as._lauf([gast_as.disktool(), "get", self.tmp, n, "--to", ziel])
            pf = os.path.join(ziel, n)
            if os.path.exists(pf):
                with open(pf, "rb") as f:
                    aus[n] = f.read()
            else:
                aus[n] = None
        return aus

    def aufraeumen(self):
        """delete the images of this run (copies; 256 MB hard disk)"""
        for n in os.listdir(self.arbeit):
            if n.endswith((".hfe", ".hfe~", ".img.gz", ".img", ".lock")):
                os.remove(os.path.join(self.arbeit, n))
        for n in ("wb", "cmdbin", "werkzeug", "usrdatei"):                  # copy of the CP/M tool chain of the boot disk
            shutil.rmtree(os.path.join(self.arbeit, n), ignore_errors=True)


def messen(arbeit, konfig, name, n=0, wdh=0, em="em256", kernel=None, behalten=False, p=None, wanduhr=7200, ersatz=None):
    """One run -> record for the JSON.  p: a profile dict (tests), else profil(name, n)."""
    arbeit = os.path.abspath(arbeit)
    shutil.rmtree(arbeit, ignore_errors=True)
    os.makedirs(arbeit)
    wurzel = KONFIG[konfig]["wurzel"]
    if not em.startswith(KONFIG[konfig].get("em", em)):    # the board of the configuration; a variant of it (+4m) stays
        em = KONFIG[konfig]["em"]
    if KONFIG[konfig]["kernel"] == "em1024" and not kernel:
        raise Fehler("%s needs --kernel (an EM1024 kernel)" % konfig)
    zusatz = None
    alt_usr = os.environ.get("MUTOS_USR_DISK")
    if name == "L1":
        import gastbau
        import kprofil
        disks, schritte, marken, zusatz = schritte_l1(arbeit, wurzel)
        if wurzel == "diskette":
            kprofil.default_usr(arbeit, [d[f] for f, d in zip(gastbau.MAKEDATEIEN, disks)])
        frist, abstand, wanduhr = 45_000_000_000, 20_000_000, 14400
    else:
        p = p or profil(name, n)
        disks, schritte, marken = schritte_profil(p, wurzel)
        frist, abstand = 30_000_000_000, 2_000_000
    if KONFIG[konfig]["kernel"] == "em1024" and wurzel == "platte":
        # plan 68: the shipped c2 reads behind its break, which is no memory on this kernel (floppy: basisbau.usr_em1024)
        import basisbau
        with open(os.environ.get("K1520_PLUS_C2") or basisbau.C2_EM1024, "rb") as f:
            zusatz = dict(zusatz or {}, **{"usr/lib/c2": f.read()})
    try:
        g = Gast(arbeit, konfig, em, kernel, disks, marken, zusatz,
                 ("dd",) if name == "L1" and wurzel == "diskette" else (), ersatz=ersatz)
    finally:
        if alt_usr is None:
            os.environ.pop("MUTOS_USR_DISK", None)
    erg = g.lauf(schritte, wdh * VERSATZ, frist, abstand, wanduhr)
    swap = SWAP_PLATTE if wurzel == "platte" else SWAP_DISKETTE
    alle = erg.pop("anfragen")
    marken = sum(1 for r in alle if ist_marke(r, swap["unit"]))
    anfragen, t0, t1 = fenster(alle, swap["unit"])
    satz = {"konfig": konfig, "em": em, "wurzel": wurzel, "kernel": g.kernelname, "kernel_sha256": g.sha, "profil": name, "n": n,
            "wdh": wdh, "versatz_takte": wdh * VERSATZ, "swap": swap, "ende": erg["ende"], "marken": marken, "tabellen": erg["tabellen"],
            "meldungen": erg["meldungen"], "maschine_s": None if t1 is None else round((t1 - t0) / HZ, 2),
            "takte": None if t1 is None else t1 - t0, "anfragen": zaehlen(anfragen, swap),
            "segmente": segmente(anfragen, swap), "zaehler": erg["zaehler"]}
    if "schirm" in erg:
        satz["schirm"] = erg["schirm"]
    satz["ersatz"] = {z: [d and hashlib.sha256(d).hexdigest()[:16], "%04o" % m] for z, (d, m) in (ersatz or {}).items()}
    if wurzel == "platte":
        import hdfs
        satz["dateilesen"] = dateilesen(anfragen, dateikarte(hdfs.FS(g.platte, 1)), swap["unit"])
    if name == "L1":
        logs = ["make.log"] if wurzel == "platte" else ["make1.log", "make2.log", "make3.log"]
        dat = g.holen(logs + ["mutos_1216"])
        satz["res"] = "".join("--- %s\n%s" % (x, (dat[x] or b"(missing)").decode("latin-1")[-600:]) for x in logs)
        satz["time"] = {}
        satz["ergebnis_sha256"] = hashlib.sha256(dat["mutos_1216"]).hexdigest() if dat["mutos_1216"] else None
        satz["ok"] = satz["ende"] == "ok" and dat["mutos_1216"] is not None
    else:
        dat = g.holen(["time.out", "res"])
        zeit = (dat["time.out"] or b"").decode("latin-1")
        satz["time"] = zeit_parsen(zeit)
        satz["meldungen"] = satz["meldungen"] + fremde_zeilen(zeit)
        res = (dat["res"] or b"").decode("latin-1")
        satz["res"] = res[-4000:]
        satz["ok"] = satz["ende"] == "ok" and marken == FENSTER and (p["erwartet"] is None or re.match(p["erwartet"], res) is not None)
    if not behalten:
        g.aufraeumen()
    with open(os.path.join(arbeit, "satz.json"), "w") as f:
        json.dump(satz, f, indent=1)
    return satz


# ------------------------------------------------------------------------------------------------ report

SPALTEN = ("maschine_s", "fs_l", "fs_s", "swap_l", "swap_s", "raw_l", "raw_s")


def werte(satz):
    k = satz["anfragen"]["klassen"]
    aus = {"maschine_s": satz["maschine_s"]}
    for kl in ("fs", "swap", "raw"):
        for r, x in (("lesen", "l"), ("schreiben", "s")):
            aus["%s_%s" % (kl, x)] = k[kl][r][0]
    return aus


def zusammen(saetze):
    """group by (configuration, profile, n): mean of the repetitions and the largest difference between them"""
    gruppen = collections.OrderedDict()
    for s in saetze:
        gruppen.setdefault((s["konfig"], s["em"], s["profil"], s["n"]), []).append(s)
    aus = []
    for (konfig, em, name, n), g in gruppen.items():
        z = {"konfig": konfig, "em": em, "profil": name, "n": n, "laeufe": len(g), "ok": all(s["ok"] for s in g),
             "ende": sorted({s["ende"] for s in g}), "mittel": {}, "streuung": {}}
        for sp in SPALTEN:
            w = [werte(s)[sp] for s in g if werte(s)[sp] is not None]
            z["mittel"][sp] = round(sum(w) / len(w), 2) if w else None
            z["streuung"][sp] = round(max(w) - min(w), 2) if w else None
        z["tabellen"] = {t: max(s["tabellen"][t] for s in g) for t in TABELLEN}
        z["meldungen"] = sorted({m for s in g for m in s["meldungen"]})
        z["zaehler"] = {k: round(sum(s["zaehler"][k] for s in g) / len(g)) for k in (g[0].get("zaehler") or {})}
        z["time"] = [s["time"] for s in g]
        aus.append(z)
    return aus


def tabelle(gruppen):
    z = ["%-4s %-3s %3s %2s %3s | %16s | %11s %11s %11s %11s %11s %11s | proc inode file" %
         ("conf", "prf", "n", "r", "ok", "machine s (diff)", "fs rd", "fs wr", "swap rd", "swap wr", "raw rd", "raw wr")]
    for g in gruppen:
        def f(sp):
            m, s = g["mittel"][sp], g["streuung"][sp]
            return "-" if m is None else "%g(%g)" % (m, s)
        z.append("%-4s %-3s %3d %2d %3s | %16s | %11s %11s %11s %11s %11s %11s | %4d %5d %4d" %
                 ((g["konfig"], g["profil"], g["n"], g["laeufe"], "yes" if g["ok"] else "NO") + tuple(f(s) for s in SPALTEN) +
                  (g["tabellen"]["proc"], g["tabellen"]["inode"], g["tabellen"]["file"])))
        if g.get("zaehler"):
            c = g["zaehler"]
            z.append("     bread %d, hit %.1f %%, dwrite %d, swout %d, swin %d" %
                     (c["bread"], 100.0 * c["bhit"] / max(c["bread"], 1), c["dwrite"], c["swout"], c["swin"]))
        if g["meldungen"] or g["ende"] != ["ok"]:
            z.append("     end %s; %s" % (",".join(g["ende"]), " | ".join(g["meldungen"])))
    return "\n".join(z)


def laeufe(a):
    aus, fehler = [], False
    for name in a.profil.split(","):
        ns = [int(x) for x in a.n.split(",")] if a.n else {"L3": L3_N, "L6": L6_N}.get(name, (0,))
        for n in ns:
            saetze = []
            for w in range(a.wdh):
                verz = os.path.join(a.arbeit, "%s-%s-n%d-w%d" % (a.konfig, name, n, w))
                try:
                    s = messen(verz, a.konfig, name, n, w, a.em, a.kernel, a.behalten, ersatz=ersatz_lesen(a.ersatz))
                except Exception as e:                      # a run that cannot be done is reported, the others go on
                    print("FAILED %s: %s" % (verz, str(e)[-3000:]), flush=True)
                    fehler = True
                    continue
                saetze.append(s)
                print(tabelle(zusammen([s])).split("\n", 1)[1], flush=True)
                aus.append(s)
                with open(os.path.join(a.arbeit, "%s-%s.json" % (a.konfig, a.profil.replace(",", "_"))), "w") as f:
                    json.dump(aus, f, indent=1)
            if saetze and not all(s["ok"] for s in saetze):
                if name in ("L3", "L6"):
                    print("%s %s: first limit at n = %d, stop" % (a.konfig, name, n), flush=True)
                    break
                fehler = True
    print(tabelle(zusammen(aus)))
    return 1 if fehler else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    la = sub.add_parser("lauf")
    la.add_argument("--konfig", choices=sorted(KONFIG), required=True)
    la.add_argument("--profil", required=True, help="comma list of %s" % ",".join(PROFILE))
    la.add_argument("--arbeit", required=True)
    la.add_argument("--n", help="L3/L6: comma list instead of the default series")
    la.add_argument("--wdh", type=int, default=2)
    la.add_argument("--em", choices=("em256", "em1024", "em1024+mapper", "em1024+mapper+4m"), default="em256")
    la.add_argument("--kernel", help="kernel file instead of the one of the configuration")
    la.add_argument("--behalten", action="store_true", help="keep the disk images")
    la.add_argument("--ersatz", action="append", help="TARGET=FILE[:MODE], replaces a program of the disks")
    be = sub.add_parser("bericht")
    be.add_argument("dateien", nargs="+")
    be.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "bericht":
        saetze = []
        for d in a.dateien:
            with open(d) as f:
                x = json.load(f)
            saetze += x if isinstance(x, list) else x["laeufe"]
        g = zusammen(saetze)
        print(tabelle(g))
        if a.json:
            with open(a.json, "w") as f:
                json.dump({"laeufe": saetze, "zusammen": g}, f, indent=1)
        return 0
    import emu
    import cpa
    if emu.fehlt() or cpa.fehlt(werkzeug=True):
        print("skip: missing emulator or CP/M tool chain")
        return 77
    a.arbeit = os.path.abspath(a.arbeit)
    os.makedirs(a.arbeit, exist_ok=True)
    return laeufe(a)


if __name__ == "__main__":
    sys.exit(main())
