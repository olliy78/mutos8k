#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
pruefen.py  -  emulator proof of MKERN (W9c2f)
==============================================

  python3 -I mutos_io/mkern/pruefen.py schreiben KERN [--out DIR] [--pad N]
        MUTOS side: boots the guest, strips the a.out header with dd, writes the transfer disk (format v1) to a blank
        disk in drive B.  KERN = a file with the 16 byte a.out header in front (like o/kern) or, with --roh, the bare image.
  python3 -I mutos_io/mkern/pruefen.py installieren TRANSFER.hfe KERN [--roh] [--pad N] [--out DIR] [--boot]
        UDOS side alone (TRANSFER.hfe from `schreiben`; KERN, --roh, --pad as given to `schreiben`, they only give the
        expected image): copy of the boot disk, MKERN put on it with the DiskTool (the "install MKERN" step, allowed once),
        run MKERN with the transfer disk in drive B, then check (CAT, DiskTool get == kernel, DiskTool check --full,
        optional --boot: BOOT MUTOS + work tests of tools/kernel/gesamtbau.boot_pruefen).
  python3 -I mutos_io/mkern/pruefen.py alles KERN [--roh] [--pad N] [--kopf TEXT --negativ] [--out DIR] [--boot]
        schreiben + installieren in one call.
  python3 -I mutos_io/mkern/pruefen.py --check
        build check of mkern.bin (exit 77 without tool chain / emulator); the emulator runs are not part of --check.
All images are COPIES in the work directory; nothing under disks/ is written.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HIER)))   # plan 66: mutos8000/mutos_io/mkern -> repo
TOOLS = os.path.join(REPO, "tools")
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "kernel"))
sys.path.insert(0, os.path.join(TOOLS, "userspace"))
import emu  # noqa: E402

SKIP = 77
MKERN_BIN = os.path.join(HIER, "mkern.bin")


def dt():
    return emu.binary("k1520disktool")


def run(*a):
    r = subprocess.run(list(map(str, a)), capture_output=True)
    if r.returncode:
        raise RuntimeError("%s: %s" % (" ".join(map(str, a[:3])), (r.stdout + r.stderr).decode("latin-1")))
    return r.stdout.decode("latin-1")


def guest_disk(name):
    import gast_as
    return gast_as.disk(name)


# ---------------------------------------------------------------- MUTOS side: write the transfer disk
def datendisk(img, dateien):
    """MUTOS disk with the commands dd/echo/wc/cat/od (copied from the cmd disk) + `dateien` {path: bytes} + end markers."""
    import w9c
    cmd = guest_disk("a5120_mutos8000_cmd_mfm.hfe")
    tmp = tempfile.mkdtemp(prefix="mkern_")
    d = {}
    try:
        for n in ("dd", "echo", "wc", "cat", "od", "ls"):
            run(dt(), "get", cmd, "bin/" + n, "--to", tmp)
            d["bin/" + n] = (open(os.path.join(tmp, "bin", n), "rb").read(), "0755")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for p, b in dateien.items():
        d[p] = (b, "0644")
    for i in range(1, 12):
        d["fertig%d" % i] = (b"ENDE%d\n" % i, "0644")
    d["fertigs"] = (b"ENDES\n", "0644")
    return w9c.hfe_bauen(img, d, len(d) + 8)


def dbg_schreiben(arbeit, befehle):
    """k1520dbg script: A = data disk on /usr, B = blank transfer disk (not mounted), C = root."""
    z = ["g 80000000", "keys BOOT\\sMUTOS\\r", "g 100000000", "eject A",
         "mount A %s/daten.hfe udos_ss77" % arbeit, "mount B %s/transfer.hfe udos_ss77" % arbeit,
         "mount C %s/root.hfe udos_ss77" % arbeit,
         "keys r", "g 100000000", "keys root\\r", "g 100000000",
         "keys /etc/mount\\s/dev/rk0\\s/usr\\r", "g 30000000",
         "keys PATH=/bin:/usr/bin:.\\r", "g 26000000"]
    for i, k in enumerate(befehle, 1):
        z.append("keys %s;cat\\s/usr/fertig%d\\r" % (k.replace(" ", "\\s"), i))
        z.append('gscreen "ENDE%d" 6000000000' % i)
        z.append("g 4000000")
    z += ["keys sync;cat\\s/usr/fertigs\\r", 'gscreen "ENDES" 300000000', "g 60000000", "screen", "q"]
    return "\n".join(z) + "\n"


def schreiben(kern, out, roh=False, pad=0, kopf=None):
    """Returns (transfer.hfe path, image bytes that MKERN has to produce, log path)."""
    os.makedirs(out, exist_ok=True)
    b = open(kern, "rb").read()
    img = b if roh else b[16:]
    if pad:
        img += b"\0" * pad
    datei = (b"\x07\x01" + b"\0" * 14 + img) if True else None      # a.out header (16 bytes) + image, like o/kern
    daten = os.path.join(out, "daten.hfe")
    datendisk(daten, {"kern": datei})
    run(dt(), "create", os.path.join(out, "transfer.hfe"), "--fs", "mutos8k_26x128_mfm")
    shutil.copyfile(guest_disk("a5120_mutos8000_root_mfm.hfe"), os.path.join(out, "root.hfe"))
    shutil.copyfile(guest_disk("a5120_mutos8000_boot_udos_k5601.hfe"), os.path.join(out, "boot.hfe"))
    befehle = ["dd if=/usr/kern of=/usr/k1 bs=16 skip=1",
               ('echo "%s" >/usr/kopf' % kopf) if kopf else 'echo "MKRN 1 `wc -c </usr/k1`" >/usr/kopf',
               "dd if=/usr/kopf of=/dev/rrk1 count=1 conv=sync",
               "dd if=/usr/k1 of=/dev/rrk1 seek=1 conv=sync",
               "wc -c /usr/k1 /usr/kopf",
               "od -c /usr/kopf"]
    skript = os.path.join(out, "schreiben.dbg")
    open(skript, "w").write(dbg_schreiben(out, befehle))
    log = os.path.join(out, "schreiben.log")
    t0 = time.time()
    with open(log, "w") as lf:
        subprocess.run(emu.tool_cmd("k1520dbg") + ["--rw", "--em", "em256", "--laufwerke", "K5601,K5601,K5601",
                       os.path.join(out, "boot.hfe"), "-x", skript], stdout=lf, stderr=subprocess.STDOUT, cwd=REPO)
    print("guest write: %.0f s wall, log %s" % (time.time() - t0, log))
    return os.path.join(out, "transfer.hfe"), img, log


# ---------------------------------------------------------------- UDOS side
def udos_lauf(out, transfer, mkern_cmd="MKERN", marker="MKERN OK", frist=6000000000, cat=True):
    """Copy of the boot disk + MKERN, boot UDOS, run MKERN (wait for `marker` on the screen), then CAT.
    Returns (boot copy, log text)."""
    boot = os.path.join(out, "udos.hfe")
    shutil.copyfile(guest_disk("a5120_mutos8000_boot_udos_k5601.hfe"), boot)
    tr = os.path.join(out, "transfer_udos.hfe")
    shutil.copyfile(transfer, tr)
    n = os.path.getsize(MKERN_BIN)
    st = tempfile.mkdtemp(prefix="mkern_put_")
    try:
        shutil.copyfile(MKERN_BIN, os.path.join(st, "MKERN"))
        # NOTE: --entry is read as decimal unless it starts with 0x; --segment and --mem are hex
        run(dt(), "put", boot, os.path.join(st, "MKERN"), "--type", "P", "--entry", "0x4000",
            "--segment", "4000+%04X" % n, "--mem", "4000:5FFF:0080")
    finally:
        shutil.rmtree(st, ignore_errors=True)
    z = ["g 80000000", "mount B %s udos_ss77" % tr, "keys %s\\r" % mkern_cmd, 'gscreen "%s" %d' % (marker, frist), "g 2000000", "screen"]
    if cat:
        z += ["keys CAT\\r", "g 600000000", "screen"]
    z.append("q")
    skript = os.path.join(out, "udos.dbg")
    open(skript, "w").write("\n".join(z) + "\n")
    log = os.path.join(out, "udos.log")
    with open(log, "w") as lf:
        subprocess.run(emu.tool_cmd("k1520dbg") + ["--rw", "--em", "em256", "--laufwerke", "K5601,K5601,K5601", boot, "-x", skript],
                       stdout=lf, stderr=subprocess.STDOUT, cwd=REPO)
    return boot, open(log, errors="replace").read()


def pruefe_udos(boot, img, out):
    """DiskTool checks: mutos_1216 read back == img, file system check, header fields."""
    erg = {}
    g = os.path.join(out, "get")
    shutil.rmtree(g, ignore_errors=True)
    run(dt(), "get", boot, "mutos_1216", "--to", g, "--fileinfo")
    gb = open(os.path.join(g, "mutos_1216"), "rb").read()
    erg["gleich"] = (gb == img)
    erg["laenge"] = (len(gb), len(img))
    erg["fileinfo"] = open(os.path.join(g, "mutos_1216.fileinfo")).read()
    erg["check"] = run(dt(), "check", boot, "--full").strip().splitlines()[-1]
    erg["ls"] = run(dt(), "ls", boot, "-l")
    return erg


def summe16(b):
    return sum(b) & 0xFFFF


def pruefen_bau():
    if emu.fehlt():
        print("UEBERSPRUNGEN: emulator project not found (set K1520EMU).")
        return SKIP
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "build.py"), "--check"])
    return r.returncode


def installieren(a, tr, img):
    """UDOS side: MKERN on a copy of the boot disk, run with transfer disk TR in drive B, check; 0 = RESULT OK."""
    os.makedirs(a.out, exist_ok=True)
    if a.negativ:
        g0 = os.path.join(a.out, "orig0")
        run(dt(), "get", guest_disk("a5120_mutos8000_boot_udos_k5601.hfe"), "mutos_1216", "--to", g0)
        img = open(os.path.join(g0, "mutos_1216"), "rb").read()
    boot, text = udos_lauf(a.out, tr, marker="ABORT" if a.negativ else "MKERN OK")
    erg = pruefe_udos(boot, img, a.out)
    scr = [z for z in text.splitlines() if z.startswith("  |") and z.strip("  |.")]
    print("\n".join(z for z in scr if "MKERN" in z or "mutos" in z or "transfer" in z or "ABORT" in z or "ERROR" in z))
    print({k: v for k, v in erg.items() if k not in ("fileinfo", "ls")})
    print(erg["fileinfo"])
    print("expected: %d bytes, sum16 %04X" % (len(img), summe16(img)))
    ok = erg["gleich"] and "ohne Befund" in erg["check"]
    if a.boot:
        import gesamtbau
        ok &= bool(gesamtbau.boot_pruefen(os.path.join(a.out, "bt"), b"", lade=boot))
    print("RESULT:", "OK" if ok else "FAILED")
    return 0 if ok else 1


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["schreiben", "installieren", "alles"])
    ap.add_argument("arg", nargs="*")
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "mkern_work"))
    ap.add_argument("--roh", action="store_true")
    ap.add_argument("--pad", type=int, default=0)
    ap.add_argument("--boot", action="store_true")
    ap.add_argument("--kopf", help="negative test: literal text for block 0 instead of MKRN 1 <length>")
    ap.add_argument("--negativ", action="store_true", help="expect ABORT and an unchanged mutos_1216 (the original of the boot disk)")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.check or not a.cmd:
        return pruefen_bau()
    if emu.fehlt():
        print("UEBERSPRUNGEN: emulator project not found (set K1520EMU).")
        return SKIP
    if a.cmd == "schreiben":
        tr, img, log = schreiben(a.arg[0], a.out, a.roh, a.pad)
        print(tr, len(img), "sum16 %04X" % summe16(img))
        return 0
    if a.cmd == "installieren":
        tr = os.path.abspath(a.arg[0])
        b = open(a.arg[1], "rb").read()
        img = (b if a.roh else b[16:]) + b"\0" * a.pad      # the image MKERN has to produce (same rule as schreiben)
        return installieren(a, tr, img)
    if a.cmd == "alles":
        tr, img, log = schreiben(a.arg[0], a.out, a.roh, a.pad, a.kopf)
        return installieren(a, tr, img)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
