#!/usr/bin/env python3
"""Pack finished MUTOS 8000 disk sets as .zip (one zip per drive configuration) and, on request, publish them as a GitHub release.

  python3 -I tools/disks/release.py saetze                                  # list the sets and their disks
  python3 -I tools/disks/release.py packen [--satz NAME ...] [--neu-bauen] [--quelle DIR] [--ziel DIR]
  python3 -I tools/disks/release.py hochladen --tag TAG [--ziel DIR] [--wirklich]

The disks of one set only work together (loader disk, root, data disks of the same recording method), so a set is the unit:
disks/release/mutos8k_<set>.zip holds the .hfe images, LIESMICH.txt (drives, which disk goes where, build commit) and SHA256SUMS.
disks/release/SHA256SUMS lists the zips.

packen --neu-bauen builds every disk freshly into a temporary folder (bau_alle.py, then bau_alle.py --v7erg; host only when the
checked-in builds of the V7 additions are current, see tools/userspace/erg.py) and records the commit it was built from.  Without
--neu-bauen the images of --quelle (default disks/gebaut/) are packed as they are; LIESMICH then says the build commit is unknown.

hochladen only prints the `gh release create` command unless --wirklich is given, and it refuses sets that were not built with
--neu-bauen from a clean, committed tree.  Uploading publishes the images (the repository is public): the owner decides.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import datetime
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HIER))
GEBAUT = pfade.ort("disks", "gebaut")
ORIGINAL = pfade.ort("disks", "original")
RELEASE = pfade.ort("disks", "release")
P = "a5120_mutos8000_"


def _daten(suf):
    """Data disks of one recording method (fm|mfm), V7 additions included (mutos-plus)."""
    return [(P + "%s_%s.hfe" % (r, suf), m) for r, m in (
        ("cmd", "Daten /mnt: Befehle (bin/, etc/)"), ("usr", "Daten /usr: C-Uebersetzer, include, lib"),
        ("bin", "Daten /tmp: adb mt tar"), ("cc1", "Daten /usr (cc1)"), ("cc2", "Daten /usr (cc2)"),
        ("nroff", "Daten: nroff"),
        ("v7erg1", "V7-Ergaenzungen 1 (Mount /v7)"), ("v7erg2", "V7-Ergaenzungen 2 (Mount /v7)"),
        ("v7erg3", "V7-Ergaenzungen 3: fsck, lpr/lpd ... (Mount /v7, Plan 56)"),
        ("v7erg4", "V7-Ergaenzungen 4: cu, uucp, G-Kermit ueber die seriellen Leitungen (Mount /v7, Plan 65 L5)"),
        ("v7erg5", "neue libc.a, libm.a, math.h, signal.h, jobctl.h, c1, cpp (Mount /v7; Plan 71 E3b, Einrichten: bauangaben_v7erg5.yaml)"),
        ("v7erg6", "mit der neuen libc.a gebundene Programme: sh init login rm ed date adb tar, nroff (Mount /v7, Plan 71 E3b)"),
        ("v7erg7", "V7-Ergaenzungen 7: cron, at, mail, units, dump/restor, Spiele (Mount /v7, Plan 71 E1)"))]


# set name -> (title, drives, [(file, role)], origin of the files: "gebaut" or "original")
SAETZE = {
    "mf3200": ("3 x MF3200 (8 Zoll, FM)", "A: Ladediskette, B:/D: Daten, C: Wurzel",
               [(P + "boot_udos_mf3200.hfe", "Ladediskette (A:)"), (P + "root_fm.hfe", "Wurzel (C:)")] + _daten("fm")),
    "k5601": ("3-4 x K5601 (5,25 Zoll, MFM)", "A: Ladediskette, B:/D: Daten, C: Wurzel",
              [(P + "boot_udos_k5601.hfe", "Ladediskette (A:)"),
               (P + "boot_udos_k5601_nur_a.hfe", "Ladediskette (A:), UDOS meldet nur A: an"),
               (P + "root_mfm.hfe", "Wurzel (C:)")] + _daten("mfm")),
    "mf3200_k5601": ("MF3200 + 2-3 x K5601", "A: MF3200 Ladediskette (FM), B:-D: K5601, C: Wurzel (MFM)",
                     [(P + "boot_udos_mf3200_k5601.hfe", "Ladediskette (A:, FM)"),
                      (P + "boot_udos_mf3200_k5601_nur_a.hfe", "Ladediskette (A:, FM), UDOS meldet nur A: an"),
                      (P + "root_mfm.hfe", "Wurzel (C:)")] + _daten("mfm")),
    "disk_8x512": ("DISK-Satz 8 x 512 (4 x K5601, MFM)", "A: Ladediskette, B: cc1, C: Wurzel, D: cc2 (Beispiel in tools/disks/README.md)",
                   [(P + "boot_udos_k5601_8x512.hfe", "Ladediskette (A:), Swap ab Block 352"),
                    (P + "root_8x512.hfe", "Wurzel DISK-ROOT (C:)"), (P + "cmd_8x512.hfe", "DISK-CMD"),
                    ("original:" + P + "cc1.td0", "DISK-CC1 (Original-TD0)"), ("original:" + P + "cc2.td0", "DISK-CC2 (Original-TD0)")]),
}


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), stdout=subprocess.PIPE, text=True, check=True).stdout.strip()


def sha256(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def neu_bauen(ordner):
    """All disks freshly into `ordner` (bau_alle.py, then --v7erg)."""
    for extra in ([], ["--v7erg"]):
        subprocess.run([sys.executable, "-I", os.path.join(HIER, "bau_alle.py"), "--ziel-ordner", ordner, "--ueberschreiben"] + extra,
                       check=True)


def gpl_quellen(teile):
    """[(name in the zip, path)]: complete source of the GPL programs on the disks of a set (GPL 2 section 3a: it goes with the binary)."""
    if not any("v7erg4" in f for f, _ in teile):
        return []
    d = os.path.join(REPO, "mutos-plus", "userspace", "ergaenzung", "gkermit")      # independent of MUTOS_SYSTEM
    r = []
    for w, ordner, namen in os.walk(d):
        ordner[:] = sorted(o for o in ordner if o == "test")
        r += [("quellen/gkermit/" + os.path.relpath(os.path.join(w, n), d), os.path.join(w, n)) for n in sorted(namen)]
    if not any(n.endswith("/COPYING") for n, _ in r):
        raise SystemExit("source of gkermit missing: " + d)
    return r


def packen(saetze, quelle, ziel, herkunft):
    """One zip per set; returns the zip paths."""
    os.makedirs(ziel, exist_ok=True)
    pfade = []
    for s in saetze:
        titel, laufwerke, teile = SAETZE[s]
        dateien = []
        for f, rolle in teile:
            p = os.path.join(ORIGINAL, f[9:]) if f.startswith("original:") else os.path.join(quelle, f)
            if not os.path.isfile(p):
                raise SystemExit("%s: %s missing (bau_alle.py%s)" % (s, p, " --v7erg" if "v7erg" in f else ""))
            dateien.append((os.path.basename(p), p, rolle))
        summen = "".join("%s  %s\n" % (sha256(p), n) for n, p, _ in dateien)
        liesmich = ("MUTOS 8000 (mutos-plus), Diskettensatz %s\n%s\nLaufwerke: %s\n\n%s\n\nDisketten:\n%s\n"
                    "Die Disketten eines Satzes gehoeren zusammen (Ladediskette, Wurzel und Daten im selben Aufzeichnungsverfahren).\n"
                    "Bau: tools/disks/bau_alle.py und bau_alle.py --v7erg; Beschreibung tools/disks/README.md.\n"
                    % (s, titel, laufwerke, herkunft, "".join("  %-50s %s\n" % (n, r) for n, _, r in dateien)))
        if gpl_quellen(teile):
            liesmich += "\nbin/gkermit auf v7erg4 steht unter der GNU GPL (Version 2 oder neuer): Quellen, Lizenztext (COPYING) und Aenderungen (HERKUNFT) in quellen/gkermit/.\n"
        zp = os.path.join(ziel, "mutos8k_%s.zip" % s)
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.writestr("LIESMICH.txt", liesmich)
            z.writestr("SHA256SUMS", summen)
            for n, p, _ in dateien:
                z.write(p, n)
            for n, p in gpl_quellen(teile):
                z.write(p, n)
        print("%s: %d disks, %d B" % (zp, len(dateien), os.path.getsize(zp)))
        pfade.append(zp)
    with open(os.path.join(ziel, "SHA256SUMS"), "w") as f:
        f.write("".join("%s  %s\n" % (sha256(p), os.path.basename(p)) for p in sorted(pfade)))
    return pfade


def hochladen(tag, ziel, wirklich):
    zips = sorted(os.path.join(ziel, f) for f in os.listdir(ziel) if f.endswith(".zip"))
    if not zips:
        raise SystemExit("no zip in %s (release.py packen --neu-bauen)" % ziel)
    herkunft = set()
    for zp in zips:
        with zipfile.ZipFile(zp) as z:
            kopf = z.read("LIESMICH.txt").decode()
        zeile = [l for l in kopf.splitlines() if l.startswith("Gebaut aus Commit")]
        if not zeile or "unveraendert" not in zeile[0]:
            raise SystemExit("%s: not built with --neu-bauen from a clean tree; refusing to publish" % zp)
        herkunft.add(zeile[0])
    if len(herkunft) != 1:
        raise SystemExit("zips come from different commits: %s" % sorted(herkunft))
    notiz = "MUTOS 8000 (mutos-plus) Diskettensaetze.  %s\nJe Laufwerksbestueckung ein .zip; Inhalt und Laufwerke in LIESMICH.txt." % herkunft.pop()
    cmd = ["gh", "release", "create", tag, "--target", git("rev-parse", "HEAD"), "--title", "MUTOS 8000 plus " + tag,
           "--notes", notiz] + zips + [os.path.join(ziel, "SHA256SUMS")]
    if not wirklich:
        print("dry run (--wirklich uploads):\n  " + " ".join("'%s'" % c if " " in c else c for c in cmd))
        return 0
    return subprocess.run(cmd, cwd=REPO).returncode


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["saetze", "packen", "hochladen"])
    ap.add_argument("--satz", action="append", choices=sorted(SAETZE), help="default: all sets")
    ap.add_argument("--neu-bauen", action="store_true")
    ap.add_argument("--quelle", default=GEBAUT)
    ap.add_argument("--ziel", default=RELEASE)
    ap.add_argument("--tag")
    ap.add_argument("--wirklich", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "saetze":
        for s, (titel, laufwerke, teile) in SAETZE.items():
            print("%s: %s; %s\n%s" % (s, titel, laufwerke, "".join("    %s  (%s)\n" % t for t in teile)))
        return 0
    if a.cmd == "hochladen":
        if not a.tag:
            ap.error("hochladen needs --tag")
        return hochladen(a.tag, a.ziel, a.wirklich)
    saetze = a.satz or list(SAETZE)
    commit = git("rev-parse", "HEAD")
    sauber = git("status", "--porcelain") == ""
    jetzt = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if not a.neu_bauen:
        packen(saetze, a.quelle, a.ziel, "Gepackt %s aus %s; Bau-Commit unbekannt (nicht mit --neu-bauen erzeugt)." % (jetzt, a.quelle))
        return 0
    tmp = tempfile.mkdtemp(prefix="m8k_release_")
    try:
        neu_bauen(tmp)
        packen(saetze, tmp, a.ziel, "Gebaut aus Commit %s (%s), %s." % (commit, "Arbeitsbaum unveraendert" if sauber else
                                                                         "Arbeitsbaum mit Aenderungen", jetzt))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
