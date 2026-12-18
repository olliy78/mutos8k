#!/usr/bin/env python3
"""Plan 65 L3: a MUTOS root disk with the device node /dev/tty2 and getty lines for tty1 and tty2 in /etc/ttys.

The DiskTool cannot add a device node to an existing image, so the disk is taken apart (`get`, with the side sheet wega-dateiangaben.txt that carries
the device nodes), the tree is changed and the disk is built again with the same file system, boot tracks, number of inodes and file system size
(like tools/disks/bau_wurzel_wega.py does for format 1).

  python3 -I tools/disks/wurzel_tty2.py QUELLE.hfe ZIEL.hfe        root disk of type 1 (mutos8k_ss77_26x128, s_isize 15, 250 blocks)
  anpassen(ordner)                                                 the change of the tree alone (also used by bau_wurzel_wega.py for type 3)

/dev/tty2 = character device 0,2 (the same driver as the console and tty1, minor 2 = SIO A33 channel B = IFSS X5); /etc/ttys gets `12tty2` behind `12tty1`
(`1` = enabled, `2` = getty mode of /etc/getty as for tty1).  Exit 77 without the emulator project.
"""
import os
import re
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import emu  # noqa: E402

BEIBLATT = "wega-dateiangaben.txt"
UHR = "536457600"                       # 1987-01-01, as bau_wurzel_wega.py
FS = "mutos8k_ss77_26x128"
INODES, BLOECKE = "104", "250"          # as M8KROOT (tools/disks/bau_wurzel.py)
TTYS_ZEILE = "12tty2\n"


class Fehler(Exception):
    pass


def disktool(*args):
    r = subprocess.run([emu.binary("k1520disktool")] + [str(a) for a in args], capture_output=True, text=True, errors="replace",
                       env=dict(os.environ, K1520_FS_UHR=os.environ.get("K1520_FS_UHR", UHR)))
    if r.returncode:
        raise Fehler("k1520disktool %s: %s%s" % (args[0], r.stdout, r.stderr))
    return r.stdout


def anpassen(ordner):
    """Change the tree `ordner` (a `get` result): add dev/tty2 to the side sheet (copy of the line of dev/tty1 with rdev 0,2) and the line for tty2 to etc/ttys.
    Idempotent."""
    pfad = os.path.join(ordner, BEIBLATT)
    zeilen = open(pfad, encoding="latin-1").read().splitlines(True)
    if not any(z.startswith("dev/tty2 ") for z in zeilen):
        i = next(k for k, z in enumerate(zeilen) if z.startswith("dev/tty1 "))
        neu = re.sub(r"rdev=\d+,\d+", "rdev=0,2", zeilen[i]).replace("dev/tty1 ", "dev/tty2 ", 1)
        neu = re.sub(r"inode=\d+", "inode=0", neu)
        zeilen.insert(i + 1, neu)
        open(pfad, "w", encoding="latin-1").write("".join(zeilen))
    ttys = os.path.join(ordner, "etc", "ttys")
    t = open(ttys, "rb").read().decode("latin-1")
    if "tty2" not in t:
        if not t.endswith("\n"):
            t += "\n"
        open(ttys, "wb").write((t + TTYS_ZEILE).encode("latin-1"))


def patch(quelle, ziel, fs=FS, inodes=INODES, bloecke=BLOECKE):
    """Build `ziel` from the root disk `quelle` (never written) with /dev/tty2 and the getty lines."""
    if os.path.exists(ziel):
        os.unlink(ziel)
    with tempfile.TemporaryDirectory(prefix="m8k_tty2_") as tmp:
        kopie = os.path.join(tmp, "quelle" + os.path.splitext(quelle)[1])
        with open(quelle, "rb") as f, open(kopie, "wb") as g:
            g.write(f.read())
        ordner = os.path.join(tmp, "baum")
        disktool("get", kopie, "--to", ordner)
        anpassen(ordner)
        boot = os.path.join(tmp, "boot.bin")
        disktool("boot-get", kopie, boot)
        neu = os.path.join(tmp, "neu" + os.path.splitext(ziel)[1])
        disktool("create", neu, "--fs", fs, "--inodes", inodes, "--blocks", bloecke)
        disktool("boot-put", neu, boot)
        disktool("put", neu, ordner)
        disktool("check", neu, "--full")
        os.replace(neu, ziel) if os.path.dirname(neu) == os.path.dirname(ziel) else open(ziel, "wb").write(open(neu, "rb").read())
    return ziel


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 2:
        print(__doc__)
        return 2
    if emu.fehlt():
        print("emulator project missing")
        return 77
    patch(a[0], a[1])
    print(disktool("ls", a[1], "-l"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
