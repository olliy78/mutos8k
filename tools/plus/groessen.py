"""Plan 53 B0: sizes (text/data/bss) of all programs and the distance to the 64 KB limit.  Host only, no guest run.

  python3 -I tools/plus/groessen.py            # Markdown tables to stdout (doc/plus/compilerprofile.md)
  python3 -I tools/plus/groessen.py --tsv      # one line per program
  python3 -I tools/plus/groessen.py --md       # the tables of doc/plus/compilerprofile.md section 3

Sources (read only):
  * originals: `k1520disktool get` from the disk images of the emulator project (via tools/emu.py); the programs of
    pipeline.PROGRAMME are byte-identical to their rebuilds (`xccalle`, doc/userspace/wk_w9b.md), so the original
    header is also the header of the mutos-plus build;
  * additions (userspace/ergaenzung/NAME/fertig/NAME.bin, the checked-in guest build), userspace/make/make.bin,
    userspace/kregress/fertig/*.bin: header of the file;
  * nroff: disk `nroff`, no source here.
The a.out header has 8 words `magic text data bss syms entry unused flag` (doc/userspace/pipeline.md).

Limit (derived from kernel/c/sys1.c getxfile + kernel/c/ureg.c estabur, not measured in the guest): exec succeeds iff
btoc(text) + btoc(data+bss) + SSIZE(5) + btoc(args) <= 256 clicks of 256 bytes.  Distance ("Abstand") here is
  256*256 - 256*(btoc(text) + btoc(data+bss)) - 5*256
i.e. what is left for heap (sbrk) and stack growth beyond the initial stack, without arguments.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import json
import os
import struct
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, os.path.join(REPO, "tools", "userspace"))
import emu          # noqa: E402
import pipeline     # noqa: E402
import uspace       # noqa: E402

KLICK = 256
SSIZE = 5
NAH = 4096          # candidates: distance below this


def btoc(x):
    return (x + KLICK - 1) // KLICK


def kopf(b):
    k = struct.unpack(">8H", b[:16])
    return k[1], k[2], k[3], k[4], k[7]       # text, data, bss, syms, flag


def abstand(t, d, b):
    return 256 * KLICK - KLICK * (btoc(t) + btoc(d + b)) - SSIZE * KLICK


def von_platte(platte, pfad, tmp):
    img = emu.mutos_disk(uspace.PLATTEN.get(platte, platte))
    ziel = os.path.join(tmp, platte)
    os.makedirs(ziel, exist_ok=True)
    p = os.path.join(ziel, pfad)
    if os.path.exists(p):
        os.remove(p)
    r = subprocess.run([emu.binary("k1520disktool"), "get", img, pfad, "--to", ziel], capture_output=True, text=True)
    if r.returncode or not os.path.isfile(p):
        return None
    return open(p, "rb").read()


def erg_programme():
    for n in pfade.eintraege("userspace", "ergaenzung"):
        f = pfade.ort("userspace", "ergaenzung", n, "fertig", n + ".bin")
        if os.path.isfile(f):
            cfg = json.load(open(pfade.ort("userspace", "ergaenzung", n, "erg.json")))
            yield n, f, cfg.get("flags", "")


def messen():
    emu.fehlt() and sys.exit(77)
    tmp = tempfile.mkdtemp(prefix="groessen_")
    erg = []
    for n, (platte, pfad, _q, _h) in pipeline.PROGRAMME.items():
        b = von_platte(platte, pfad, tmp)
        if b is None:
            erg.append(dict(name=n, art="orig", fehlt=True))
            continue
        t, d, bs, sy, fl = kopf(b)
        erg.append(dict(name=n, art="orig", disk=platte, pfad=pfad, text=t, data=d, bss=bs, datei=len(b), flag=fl))
    b = von_platte("nroff", "bin/nroff", tmp)
    t, d, bs, sy, fl = kopf(b)
    erg.append(dict(name="nroff", art="ohnequelle", disk="nroff", pfad="bin/nroff", text=t, data=d, bss=bs, datei=len(b), flag=fl))
    for n, f, fl_cc in erg_programme():
        b = open(f, "rb").read()
        t, d, bs, sy, fl = kopf(b)
        erg.append(dict(name=n, art="erg", text=t, data=d, bss=bs, datei=len(b), flag=fl, ccflags=fl_cc))
    f = pfade.ort("userspace", "make", "make.bin")
    b = open(f, "rb").read()
    t, d, bs, sy, fl = kopf(b)
    erg.append(dict(name="make", art="eigen", text=t, data=d, bss=bs, datei=len(b), flag=fl))
    kd = pfade.ort("userspace", "kregress", "fertig")
    for n in sorted(os.listdir(kd)):
        if n.endswith(".bin"):
            b = open(os.path.join(kd, n), "rb").read()
            t, d, bs, sy, fl = kopf(b)
            erg.append(dict(name=n[:-4], art="kreg", text=t, data=d, bss=bs, datei=len(b), flag=fl))
    # tool chain helpers built locally (work/ is git-ignored: NOT checked in, state of the file at the time of the run)
    for rel, nm in [("userspace/c2/work/bau/c2x_c2.bin", "c2x"), ("userspace/cc/work/bau/xcc_c2_s.bin", "xcc")] + \
            [("userspace/c2/work/bau/%s_c2.bin" % v, v) for v in ("c2xas", "c2xc0", "c2xc1", "c2xcc", "c2xcpp", "c2xcv", "c2xed", "c2xhz", "c2xld", "c2xk")]:
        f = pfade.ort(rel)
        if os.path.isfile(f):
            b = open(f, "rb").read()
            t, d, bs, sy, fl = kopf(b)
            erg.append(dict(name=nm, art="lokal", text=t, data=d, bss=bs, datei=len(b), flag=fl))
    for e in erg:
        if not e.get("fehlt"):
            e["gesamt"] = e["text"] + e["data"] + e["bss"]
            e["abstand"] = abstand(e["text"], e["data"], e["bss"])
    return erg



# ---- annotations (hand-maintained, from the documents named in doc/plus/compilerprofile.md) --------------------------------------
STD_BUCHSTABEN = "pcmzkwWs73tr546eandgoquv"      # the standard letter set of xcc for most originals (c2gegen.c2x_flags)

# test coverage of the ORIGINAL programs: (class, evidence).  J = function test in the guest with evaluated output, S = weak (only
# "no error text"/"not empty"/helper tool), I = only indirect (helper in another test), N = none (byte identity to the original only).
TEST_ORIG = {
    "sh": ("J", "Arbeitstests b2,b3 (Pipes), alle Plan-60-Jobs laufen unter sh"),
    "init": ("J", "Boot bis login: (test_plus_cpa_io C3.3, kregress BOOT)"),
    "getty": ("J", "Boot bis login: (test_plus_cpa_io C3.3)"),
    "login": ("J", "Anmeldung root im io-Test C3.4 (Boot bis #)"),
    "mount": ("J", "kregress kmount, test_plus_cpa_k62b/k62c/k63"),
    "umount": ("J", "kregress kmount, test_plus_cpa_k62b/k62c/k63"),
    "sync": ("S", "in fast allen Tests benutzt, Wirkung (Schreiben) nur indirekt (k62/k63 lesen zurueck)"),
    "cat": ("J", "Arbeitstests b3,b7; kregress"),
    "stty": ("N", "kein Test (io-Test C3.4 prueft die Tastenzeichen des Treibers, nicht das Programm)"),
    "date": ("S", "Arbeitstest b6 nur 'nicht leer'; k63 setzt das Datum mit date und liest es nicht zurueck"),
    "ls": ("J", "Arbeitstests b1,b5,b7"),
    "chmod": ("N", ""), "kill": ("N", ""), "ln": ("N", ""),
    "cp": ("I", "Hilfswerkzeug in kregress (mount, raw, Wechselplatten), Ergebnis wird ausgewertet"),
    "echo": ("J", "kregress (m1), k63/k64 Marken"), "pwd": ("N", ""), "rmdir": ("J", "test_plus_cpa_k63 (Verzeichnisse anlegen/entfernen)"),
    "mkdir": ("J", "test_plus_cpa_k63"), "wc": ("N", ""), "size": ("N", ""),
    "mkfs": ("J", "test_plus_cpa_k63 (mkfs im Gast), k64 (Prototyp, 128-Block-Grenze)"),
    "ncheck": ("J", "k63/k64 (Ausgabe gegen Host-Erwartung)"), "icheck": ("J", "k63/k64, kregress"),
    "clri": ("J", "test_plus_cpa_k64 (clri + icheck -s)"), "mknod": ("N", "k64 benutzt mknod() als Systemaufruf, nicht das Programm"),
    "dcheck": ("J", "k63/k64, kregress"), "df": ("J", "k63/k64 (Blockzahl gegen Host)"),
    "rm": ("J", "k63 (Dateien loeschen, df danach)"), "mv": ("N", ""), "od": ("I", "als Hilfsmittel in den Tests col/tabs (erg), Ausgabe wird verglichen"),
    "who": ("N", ""), "cmp": ("J", "kregress (Plattenvergleiche m1/raw)"), "nm": ("N", ""), "strip": ("N", ""), "chown": ("N", ""),
    "dd": ("J", "kregress raw (Rohgeraet)"), "pr": ("N", ""), "passwd": ("N", ""),
    "ar": ("I", "Test ranlib (erg) ruft ar r / ar t"), "ed": ("N", ""), "hex": ("N", ""), "convert": ("N", ""),
    "mt": ("N", "kein Bandgeraet im Emulator"), "tar": ("N", ""), "adb": ("N", "Plan 59: Vergleich gegen Original, Bytegleichheit"),
    "cc": ("J", "Arbeitstests b4,b8,b9, Selbstbau-Fixpunkt"), "ld": ("J", "Arbeitstest b8, Fixpunkt"),
    "as": ("J", "Arbeitstest b4, Fixpunkt"), "cpp": ("J", "ueber cc (b4, Fixpunkt)"), "c0": ("J", "ueber cc (b4,b8, Fixpunkt)"),
    "c1": ("J", "ueber cc (b4,b8, Fixpunkt)"), "c2": ("J", "Arbeitstest b9 (cc -O, Groesse prf.o 1600 B), Fixpunkt"),
    "ps": ("J", "Arbeitstest b10, k65"), "pstat": ("J", "Arbeitstest pp (pi, pf schwach), k65"),
    "nroff": ("N", "kein Quelltext, kein Test"),
}
# limits with evidence (doc/plan/53 section 2.2 and documents named there)
LIMIT = {
    "as": "symbol table overflow ab ~1500 lokalen Marken je Unterprogramm, overflow of __constk__ ab ~3000 Konstanten (werkzeugkette/as_dialekt.md); as_y.c, as_code.c, as_tab.c ohne -O (userspace/as/link.txt)",
    "c2": "Halde 61K bei as_code mit `c2 -` (wk_w10w.md 2a): bei 64 KB Segment ~4,5 KB Reserve zur Spitze; F5 (sbreak ohne Pruefung)",
    "yacc": "nur Klasse SMALL (300 Zustaende, 200 Produktionen, 127 Terminale), groessere Grammatiken: out of space (erg_e3a.md, README E3)",
    "vmake": "kennt $(X:.c=.o) nicht (erg_e3b.md)",
    "dc": "ohne -O (Zyklusgrenze; erg_e3c.md), in 3 Dateien geteilt (as-Grenze)", "bc": "ohne -O (c2 bricht ab; erg_e3c.md), MEMSIZE 4000",
    "lex": "ohne -O (Abbruch nach 18e9 Zyklen; erg_e3d.md), -DSMALL",
    "fsck": "in 3 Dateien geteilt, Rohlesen hoechstens 8 Bloecke (README Plan 56)", "ncheck": "HSIZE 1103 (test_plus_cpa_k64)",
    "mkfs": "128-Block-Grenze (test_plus_cpa_k64)", "tail": "tail -2 ohne Schlusszeilenumbruch: drei Zeilen (offen, README)",
    "cpp": "symsiz 500 (Abweichung von V7, wk_w2.md)", "c0": "HSHSIZ 420 (wk_w4.md)",
    "c1": "im Original-Bau ohne c2-Regeln (wk_w10an.md); keine Groessengrenze gemessen",
    "fgrep": "BSS 49182 B gemessen (Ursache nicht untersucht)",
}
ERG_SCHWACH = {
    "tty": "nur ohne Terminal getestet", "time": "nur Aufruf und Exitstatus", "nice": "nur Aufruf und Exitstatus",
    "look": "ohne /usr/dict/words", "find": "Erwartung = Gastausgabe, von Hand gegen das Handbuch geprueft", "du": "nur Dateizweig",
    "diffh": "diff -h im Gast nicht testbar", "file": "erkennt keine Z8000-Programme (V7-Magic)",
    "uname": "Erwartung auf plus abweichend (BEKANNT_PLUS)", "mesg": "stderr auf /dev/console",
}


def bauweg_orig(n):
    import c2gegen
    import xcc
    if n not in pipeline.XCC_GLEICH:
        return "nicht in XCC_GLEICH"
    var = c2gegen.c2x_variante(n)
    fl = c2gegen.c2x_flags(n, xcc.REGELN, ("R3",))
    std = "Std-Satz" if fl == STD_BUCHSTABEN else ("Std+" + fl.replace(STD_BUCHSTABEN, "")[:8] if fl.startswith(STD_BUCHSTABEN) else ("-X" + fl if fl else "ohne -X"))
    z = "xcc %s %s" % (var, std)
    if pipeline.XCC_VARIANTE.get(n):
        z += "; Quelle " + pipeline.XCC_VARIANTE[n]
    lt = pfade.ort("userspace", n, "link.txt")
    if os.path.isfile(lt):
        no = [t.split()[0] for t in open(lt) if "noopt" in t.split()[1:]]
        if no:
            z += "; noopt: " + ",".join(no)
    # every program has userspace/libc_alt/NAME/libc_alt.a; for sh, sync, getty the build with the disk libc.a is byte-equal (README Plan 42-44)
    z += "; libc alt" if os.path.isfile(pfade.ort("userspace", "libc_alt", n, "libc_alt.a")) else "; libc Disk"
    return z


def md(erg):
    o = []
    anz = lambda e: "%d / %d / %d" % (e["text"], e["data"], e["bss"])
    flagm = lambda e: ("**<4 KB**" if e["abstand"] < NAH else ("<8 KB" if e["abstand"] < 8192 else ""))
    t = [e for e in erg if e["art"] in ("orig", "ohnequelle") and not e.get("fehlt")]
    o.append("### Originalprogramme der MUTOS-Disketten (nach Abstand aufsteigend)\n")
    o.append("| Programm | Disk | Text / Daten / BSS (B) | Summe | Abstand (B) | Marke | Profil | Bauweg auf mutos-plus | Funktionstest | Limit mit Beleg |")
    o.append("|---|---|---|---|---|---|---|---|---|---|")
    for e in sorted(t, key=lambda x: x["abstand"]):
        n = e["name"]
        k, ev = TEST_ORIG.get(n, ("?", ""))
        tt = {"J": "ja", "S": "schwach", "I": "nur indirekt", "N": "nein", "?": "?"}[k] + ((": " + ev) if ev else "")
        bw = "keine Quelle" if e["art"] == "ohnequelle" else bauweg_orig(n)
        o.append("| %s | %s | %s | %d | %d | %s | o | %s | %s | %s |" % (n, e["disk"], anz(e), e["gesamt"], e["abstand"], flagm(e), bw, tt, LIMIT.get(n, "")))
    o.append("")
    o.append("### Ergaenzungen unter userspace/ergaenzung (nur mutos-plus; nach Abstand aufsteigend)\n")
    o.append("| Programm | Text / Daten / BSS (B) | Summe | Abstand (B) | Marke | Profil | Bauweg | Funktionstest | Limit mit Beleg |")
    o.append("|---|---|---|---|---|---|---|---|---|")
    for e in sorted([x for x in erg if x["art"] == "erg"], key=lambda x: x["abstand"]):
        n = e["name"]
        prof = "n" if "-O" not in e["ccflags"] else "o"
        bw = "Gast cc %s (ausgelieferter c2, libc.a der Diskette)" % e["ccflags"]
        tt = "ja (erg.py test)" + ((", schwach: " + ERG_SCHWACH[n]) if n in ERG_SCHWACH else "")
        o.append("| %s | %s | %d | %d | %s | %s | %s | %s | %s |" % (n, anz(e), e["gesamt"], e["abstand"], flagm(e), prof, bw, tt, LIMIT.get(n, "")))
    o.append("")
    o.append("### Eigenbau und Werkzeughilfen\n")
    o.append("| Programm | Art | Text / Daten / BSS (B) | Summe | Abstand (B) | Marke | Bemerkung |")
    o.append("|---|---|---|---|---|---|---|")
    for e in sorted([x for x in erg if x["art"] in ("eigen", "lokal")], key=lambda x: x["abstand"]):
        bem = {"eigen": "userspace/make/make.bin, Eigenbau; Funktionstest userspace/make/test (Arbeitstest, nicht in pytest)",
               "lokal": "userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md)"}[e["art"]]
        if e["name"] == "xcc":
            bem = "userspace/cc/work/bau/xcc_c2_s.bin (lokal); Wrapper, kein Heap-Problem erwartet (Annahme)"
        o.append("| %s | %s | %s | %d | %d | %s | %s |" % (e["name"], e["art"], anz(e), e["gesamt"], e["abstand"], flagm(e), bem))
    o.append("")
    k = sorted([x for x in erg if x["art"] == "kreg"], key=lambda x: x["abstand"])
    o.append("### Kernel-Testprogramme userspace/kregress (Plan 60)\n")
    o.append("%d Programme (%s); kleinster Abstand %d B (%s), groesster Summe %d B.  Sie sind selbst Tests, kein Profilkandidat." %
             (len(k), " ".join(x["name"] for x in k), k[0]["abstand"], k[0]["name"], max(x["gesamt"] for x in k)))
    return "\n".join(o)


def main():
    erg = messen()
    if "--tsv" in sys.argv:
        for e in sorted(erg, key=lambda x: x.get("abstand", 0)):
            print("\t".join(str(e.get(k, "")) for k in ("name", "art", "text", "data", "bss", "gesamt", "abstand")))
        return 0
    if "--md" in sys.argv:
        print(md(erg))
        return 0
    print(json.dumps(erg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
