#!/usr/bin/env python3
"""Root disk in format 1 (wega_ds80_9x512, 1440 blocks) from an existing MUTOS root disk (plan 54a K6.5, doc/plus/cpa.md 13).

The tree (files, directories, device nodes, modes, owners, times) is taken out with `k1520disktool get`, a file system of
1026 blocks is created and filled with `put`; blocks 1026..1439 stay outside the file system, they are the swap area of
the mutos-plus kernel (kernel/c/rk.c, swapcfg).  The result is read back and compared entry by entry with the source.
Hard links (a non-directory with nlink > 1) are not carried over by the DiskTool: the tool stops on them.

  python3 -I tools/disks/bau_wurzel_wega.py [--quelle IMAGE] [--ziel disks/gebaut/cpa/root_wega.img] [--ueberschreiben]

The result is a raw sector image (block n = byte n*512); in the emulator: `mount C root_wega.img ds80_9x512`.
Exit 77 without the emulator project or the source disk.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import struct
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import emu  # noqa: E402  (tools/emu.py)

FSNAME = "wega_ds80_9x512"
FSIZE = 1026            # file system blocks = swplo of the kernel for a format 1 root (57 cylinders)
NSWAP = 414             # swap blocks behind it (23 cylinders)
BLOCKS = FSIZE + NSWAP  # 1440, the whole disk
QUELLE = "a5120_mutos8000_root_mfm.hfe"
UHR = "536457600"       # 1987-01-01
BEIBLATT = "wega-dateiangaben.txt"
SKIP = 77
FELDER = ("art", "mode", "uid", "gid", "nlink", "rdev", "mtime")


class Fehler(Exception):
    pass


def disktool(*args):
    umgebung = dict(os.environ, K1520_FS_UHR=os.environ.get("K1520_FS_UHR", UHR))
    r = subprocess.run([emu.binary("k1520disktool")] + [str(a) for a in args], capture_output=True, text=True,
                       errors="replace", env=umgebung)
    if r.returncode:
        raise Fehler("k1520disktool %s: %s%s" % (args[0], r.stdout, r.stderr))
    return r.stdout


def baum(abbild, ordner, anpassen=None):
    """`get` the whole image into `ordner` -> {path: (fields of the side sheet, file contents or None)}.  anpassen(ordner): change of the tree before it is read (plan 65 L3)."""
    disktool("get", abbild, "--to", ordner)
    if anpassen:
        anpassen(ordner)
    aus = {}
    with open(os.path.join(ordner, BEIBLATT), encoding="latin-1") as f:
        for z in f:
            if z.startswith("#") or not z.strip():
                continue
            teile = z.split()
            felder = dict(t.split("=", 1) for t in teile[1:])
            inhalt = None
            if felder["art"] == "-":
                with open(os.path.join(ordner, teile[0]), "rb") as d:
                    inhalt = d.read()
            aus[teile[0]] = (felder, inhalt)
    return aus


def vergleich(soll, ist):
    """-> list of differences between two trees of baum() (inode numbers, atime, ctime and the root mtime may differ)."""
    f = ["missing %s" % p for p in sorted(set(soll) - set(ist))]
    f += ["extra %s" % p for p in sorted(set(ist) - set(soll))]
    for p in sorted(set(soll) & set(ist)):
        a, b = soll[p], ist[p]
        for k in FELDER:
            if p == "." and k == "mtime":
                continue
            if a[0].get(k) != b[0].get(k):
                f.append("%s: %s %s -> %s" % (p, k, a[0].get(k), b[0].get(k)))
        if a[1] != b[1]:
            f.append("%s: contents differ" % p)
    return f


def superblock(abbild):
    """-> (s_isize, s_fsize) of a raw sector image (block 1, big endian)."""
    with open(abbild, "rb") as f:
        f.seek(512)
        return struct.unpack(">HI", f.read(6))


def bauen(quelle, ziel, ausgabe=print, tty2=False):
    """Build `ziel` (.img) from the root disk `quelle` (never written).  Raises Fehler; `ziel` only exists when all is well.
    tty2: the root with /dev/tty2 and the getty lines for tty1 and tty2 in /etc/ttys (plan 65 L3, tools/disks/wurzel_tty2.py)."""
    if not ziel.endswith(".img"):
        raise Fehler("the target must be a .img file (raw sector image)")
    if FSIZE + NSWAP != 1440:
        raise Fehler("layout does not fill the disk")
    with tempfile.TemporaryDirectory(prefix="m8k_wega_") as tmp:
        kopie = os.path.join(tmp, "quelle" + os.path.splitext(quelle)[1])
        with open(quelle, "rb") as f, open(kopie, "wb") as g:
            g.write(f.read())
        ordner = os.path.join(tmp, "baum")
        anp = None
        if tty2:
            sys.path.insert(0, HIER)
            import wurzel_tty2
            anp = wurzel_tty2.anpassen
        soll = baum(kopie, ordner, anp)
        for p, (felder, _) in soll.items():
            if felder["art"] != "d" and felder.get("nlink") != "1":
                raise Fehler("%s has %s links: hard links are not supported" % (p, felder.get("nlink")))
        neu = os.path.join(tmp, "neu.img")
        disktool("create", neu, "--fs", FSNAME, "--blocks", FSIZE, "--label", "root")
        disktool("put", neu, ordner)
        isize, fsize = superblock(neu)
        if fsize > FSIZE:
            raise Fehler("s_fsize %d > %d: the swap area would destroy the file system" % (fsize, FSIZE))
        pruefung = disktool("check", neu, "--full")
        if "ohne Befund" not in pruefung:
            raise Fehler("check --full: " + pruefung)
        f = vergleich(soll, baum(neu, os.path.join(tmp, "zurueck")))
        if f:
            raise Fehler("the new disk differs from the source:\n  " + "\n  ".join(f))
        os.makedirs(os.path.dirname(os.path.abspath(ziel)), exist_ok=True)
        with open(neu, "rb") as f, open(ziel, "wb") as g:
            g.write(f.read())
    ausgabe("%s: %d entries, s_isize %d, s_fsize %d, swap %d..%d" % (ziel, len(soll), isize, fsize, FSIZE, BLOCKS - 1))
    return ziel


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--quelle", help="existing MUTOS root disk (default: %s)" % QUELLE)
    ap.add_argument("--ziel", default=pfade.ort("disks", "gebaut", "cpa", "root_wega.img"))
    ap.add_argument("--ueberschreiben", action="store_true", help="replace an existing target")
    ap.add_argument("--tty2", action="store_true", help="plan 65 L3: with /dev/tty2 and getty lines for tty1 and tty2 in /etc/ttys")
    a = ap.parse_args(argv)
    if emu.fehlt():
        print("SKIP: emulator project not found (set K1520EMU)")
        return SKIP
    quelle = a.quelle or emu.mutos_disk(QUELLE)
    if not os.path.isfile(quelle):
        print("SKIP: source disk missing:", quelle)
        return SKIP
    if os.path.exists(a.ziel) and not a.ueberschreiben:
        print("%s exists; use --ueberschreiben or another --ziel" % a.ziel)
        return 1
    try:
        bauen(quelle, os.path.abspath(a.ziel), tty2=a.tty2)
    except Fehler as e:
        print("FAILED:", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
