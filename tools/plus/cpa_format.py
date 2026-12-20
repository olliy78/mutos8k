#!/usr/bin/env python3
"""Plan 57 F1: host side of the CP/A test program `fmttest` (formats cylinders with the track writer of versuche/plus_cpa/fmtrk.inc).

  com()                       build FMTTEST.COM (versuche/plus_cpa/fmttest_main.mac + fmtrk.inc through M80/LINKMT)
  lauf(arbeit, parm, fs|src)  boot the plain CP/A (drive A: with FMTTEST.COM), B: = new disk `create --fs <fs>` or a copy of `src`,
                              run FMTTEST with the parameter bytes `parm`; returns (screen text, path of the changed B: image)
  verify(img)                 `disk verify` of the debugger for the image (text)
  measure(img)                `k1520disktool measure`

parm = [drive (0 = A:), mode (0 MFM, 1 FM), nsec, size code, gap 3, first cylinder, last cylinder, heads, fill byte]
Exit code 77 without emulator / tool chain (the callers skip).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import shutil
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
import cpa  # noqa: E402
import emu  # noqa: E402

REPO = emu.repo()
QUELLE = pfade.ort("versuche", "plus_cpa")


def quelltext():
    """Source of FMTTEST: driver + track writer."""
    with open(os.path.join(QUELLE, "fmttest_main.mac")) as f:
        main = f.read()
    with open(os.path.join(QUELLE, "fmtrk.inc")) as f:
        inc = f.read()
    return main + inc + "\n\tEND\tSTART\n"


def com(meldungen=None, arbeit=None):
    import tempfile
    d = arbeit or tempfile.mkdtemp(prefix="fmttest_")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "fmttest.mac"), "w") as f:
        f.write(quelltext())
    return cpa.com("fmttest", d, meldungen)


def lauf(arbeit, parm, fs=None, src=None, frist=900, takte=3_000_000_000):
    """Run FMTTEST; returns (screen, B: image)."""
    cpa._need(True)
    shutil.rmtree(arbeit, ignore_errors=True)
    os.makedirs(arbeit)
    c = bytearray(com(arbeit=os.path.join(arbeit, "src")))
    c[3:3 + len(parm)] = bytes(parm)
    sysd = cpa.diskette(arbeit, "sys.hfe", cpa.CPA_SYS, {"FMTTEST.COM": bytes(c)})
    b = os.path.join(arbeit, "b.hfe")
    if src:
        shutil.copyfile(src, b)
    else:
        r = subprocess.run([emu.binary("k1520disktool"), "create", b, "--fs", fs], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("create failed: " + r.stdout + r.stderr)
    log = cpa.lauf_dbg(arbeit, ["keys FMTTEST\\r", 'gscreen /FMT (DONE|ERR)/ %d' % takte, "g 3000000", "screen"], sysd, b=b, gide=False, rw=True, frist=frist)
    return cpa.schirm(log), b


def verify(img, sys_img):
    s = os.path.join(os.path.dirname(img), "verify.dbg")
    with open(s, "w") as f:
        f.write("disk verify B\nq\n")
    r = subprocess.run([emu.binary("k1520dbg"), "--em", "em256", sys_img, "-b", img, "-x", s], capture_output=True, text=True, timeout=300,
                       stdin=subprocess.DEVNULL)
    return r.stdout + r.stderr


def measure(img):
    r = subprocess.run([emu.binary("k1520disktool"), "measure", img], capture_output=True, text=True)
    return r.stdout + r.stderr


def lauf_acht(arbeit, parm, frist=900, takte=3_000_000_000):
    """Like lauf(), but on the 3-drive variant (A: 8" MF3200 = FM): FMTTEST.COM sits on a copy of the 8" boot disk (drive A:); the cylinders given
    in `parm` of drive A: are formatted (use cylinders behind the system tracks and the files, e.g. 70..76).  Returns (screen, image of A:)."""
    import cpa_disk
    cpa._need(True)
    shutil.rmtree(arbeit, ignore_errors=True)
    os.makedirs(arbeit)
    c = bytearray(com(arbeit=os.path.join(arbeit, "src")))
    c[3:3 + len(parm)] = bytes(parm)
    boot0 = cpa_disk.bootdiskette(arbeit, variante="acht")
    a = cpa.diskette(arbeit, "a.hfe", boot0, {"FMTTEST.COM": bytes(c)})
    b = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS)
    d = cpa.diskette(arbeit, "c.hfe", cpa.GIDE_SYS)
    log = cpa.lauf_dbg(arbeit, ["keys FMTTEST\\r", 'gscreen /FMT (DONE|ERR)/ %d' % takte, "g 3000000", "screen"], a, b, d,
                       laufwerke=cpa_disk.LAUFWERKE_8Z, rw=True, frist=frist, name="acht")
    return cpa.schirm(log), a
