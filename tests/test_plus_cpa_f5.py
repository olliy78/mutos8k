"""Guard for plan 57 F3..F6: format a floppy from inside MUTOS (`format /dev/rrkN` -> ioctl -> mailbox direction 2 -> mutoscpa track writer).

Guest (`gast`), over the 3-drive CP/A variant (A: 8" MF3200 = FM, B:/C: K5601 = MFM); needs K1520_PLUS_KERNEL=<mutos_1216 with rkioctl>
and the program `format` (userspace/ergaenzung/format/fertig/format.bin).  Root = unit 2, the commands (mkfs, cp, cmp) come from the
command disk mounted as /usr (unit 1, drive C:); the disk under test starts in ANOTHER geometry, so the format must change it.
Each run: format -y, mkfs, mount, copy a file, cmp, the refusals (mounted unit, root unit), umount; host: `measure`, `check --full`
of the formatted + made disk (read by the emulator's DiskTool, not only by mutoscpa), and the label sectors of track 0.
 * MFM (5.25"): type 1 (77 x 26x128), type 2 (track 0 26x128, 1..76 8x512), type 3 (WEGA 80 x 2 x 9x512)
 * FM (8"): type 1, type 2
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import cpa  # noqa: E402
import cpa_acht  # noqa: E402
import emu  # noqa: E402
import gast_as  # noqa: E402

gast = pytest.mark.gast
FORMAT_BIN = pfade.pfad("userspace", "ergaenzung", "format", "fertig", "format.bin")


def _need():
    if cpa.fehlt(True) or not (cpa.CPA_SYS and os.path.isfile(cpa.CPA_SYS)):
        pytest.skip("emulator / CP/M tool chain / plain CP/A disk missing")
    if not os.environ.get("K1520_PLUS_KERNEL"):
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 with the format ioctl (plan 57 F4)")
    if not FORMAT_BIN.is_file():
        pytest.skip("userspace/ergaenzung/format/fertig/format.bin missing (tools/userspace/erg.py alles format; ablegen)")


def _disktool(*args):
    r = subprocess.run([emu.binary("k1520disktool")] + [str(a) for a in args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def _kopie(arbeit, name, quelle):
    p = os.path.join(arbeit, name)
    shutil.copyfile(quelle, p)
    return p


def _roh(img, ziel):
    """Raw sector image of an hfe (track 0 first: 26 sectors of 128 byte in ID order)."""
    rc, o = _disktool("save-as", img, ziel)
    assert rc == 0, o
    return open(ziel, "rb").read()


def _lauf(tmp_path, name, ziel_fs, typ, wo):
    """wo = "MFM": target in drive B: (unit 0), root FM in A:; "FM": target in drive A: (unit 3), root MFM in B:."""
    _need()
    arbeit = os.path.join(str(tmp_path), name)
    os.makedirs(arbeit)
    cmd = gast_as.disk("a5120_mutos8000_cmd_mfm.hfe")
    ziel = os.path.join(arbeit, "ziel.hfe")
    rc, o = _disktool("create", ziel, "--fs", ziel_fs)
    assert rc == 0, o
    if wo == "MFM":
        root = _kopie(arbeit, "root_fm.hfe", gast_as.disk("a5120_mutos8000_root_fm.hfe"))
        platten = {"A": root, "B": ziel, "C": _kopie(arbeit, "cmd_mfm.hfe", cmd)}
        laufwerke, formate, dev, rk = (1, 2, 0, 3), (typ, 1, 1, 1), "/dev/rrk0", "/dev/rk0"
    else:
        root = _kopie(arbeit, "root_mfm.hfe", gast_as.disk("a5120_mutos8000_root_mfm.hfe"))
        platten = {"A": ziel, "B": root, "C": _kopie(arbeit, "cmd_mfm.hfe", cmd)}
        laufwerke, formate, dev, rk = (3, 2, 1, 0), (1, 1, 1, typ), "/dev/rrk3", "/dev/rk3"
    blocks = {1: 494, 2: 608, 3: 1440}[typ]
    opt = {1: "", 2: "-b 608", 3: "-t 3"}[typ]
    befehle = [
        "format -y %s %s >f1 2>&1" % (opt, dev),
        "/usr/etc/mkfs %s %d >m1 2>&1" % (dev, blocks),
        "/etc/mount %s /mnt >mo 2>&1" % rk,
        "cp /usr/bin/cmp /mnt/w1 >c1 2>&1",
        "sync",
        "cmp /mnt/w1 /usr/bin/cmp >c2 2>&1",
        "format -y %s >f3 2>&1" % dev,                       # mounted: refused
        "/etc/umount %s >um 2>&1" % rk,
        "format -y /dev/rrk2 >f4 2>&1",                      # root: refused
    ]
    rc, o = _disktool("put", root, *cpa_acht.marker_dateien(arbeit, befehle))
    assert rc == 0, o
    rc, o = _disktool("put", root, str(FORMAT_BIN) + "")
    assert rc == 0, o
    rc, o = _disktool("attr", root, "format.bin", "--mode", "0755")
    rueck = ["f1", "m1", "mo", "c1", "c2", "f3", "um", "f4"]
    befehle = [b.replace("format -y", "/format.bin -y") for b in befehle]
    aus = {}
    erg = cpa_acht.lauf(arbeit, platten, befehle, rueck, laufwerke=laufwerke, formate=formate,
                        mounts=[("/dev/rk1", "/usr")], kernel=open(os.environ["K1520_PLUS_KERNEL"], "rb").read(),
                        tmp_laufwerk="A" if wo == "MFM" else "B", marker="/", ausgabe=aus, wanduhr=3500)
    print("run time %.0f s" % aus["dauer"])
    txt = {k: (v or b"").decode("latin-1") for k, v in erg.items()}      # an empty file is not returned by the DiskTool
    for k in rueck:
        print(k, "->", txt[k].strip()[-300:])
    return arbeit, os.path.join(arbeit, "img_%s.hfe" % ("B" if wo == "MFM" else "A")), txt      # cpa_acht.lauf works on copies of the images


def _pruefen(arbeit, ziel, txt, typ, blocks, enc, check=True):
    assert "done, %d blocks readable" % blocks in txt["f1"], txt["f1"]
    assert txt["c1"] == "" and txt["c2"] == "" and txt["mo"] == "" and txt["um"] == "", (txt["c1"], txt["c2"], txt["mo"], txt["um"])   # cp, cmp, mount, umount: silent
    assert "unit mounted, root" in txt["f3"] and "unit mounted, root" in txt["f4"], (txt["f3"], txt["f4"])
    m = _disktool("measure", ziel)[1]
    print(m)
    if typ == 1:
        assert re.search(r"c0h0\.\.c76h0 : 26 Sektoren a 128 B, IDs 1-26, %s" % enc, m), m
    elif typ == 2:
        assert re.search(r"c0h0 : 26 Sektoren a 128 B, IDs 1-26, %s" % enc, m), m
        assert re.search(r"c1h0\.\.c76h0 : 8 Sektoren a 512 B, IDs 1-8, %s" % enc, m), m
    else:
        assert re.search(r"Zylinder 0-79, Koepfe 0-1", m) and re.search(r"c0h0\.\.c79h1 : 9 Sektoren a 512 B, IDs 1-9, mfm", m), m
    if check:       # the DiskTool has no file system entry for 8 x 512 in FM (type 2 in the 8" drive, plan 58: not a MUTOS original); the guest cmp covers it
        rc, o = _disktool("check", ziel, "--full")
        assert rc == 0 and "ohne Befund" in o, o
    # the label of track 0 (types 1 and 2): sector 5 ERMAP, sector 7 VOL1MUTOS, byte 75 = 40H (128) / F2H (512), rest E5H
    if typ in (1, 2) and check:      # (save-as needs a known format, as for check)
        roh = _roh(ziel, os.path.join(arbeit, "ziel.img"))
        sek = [roh[i * 128:(i + 1) * 128] for i in range(26)]
        assert sek[4][:5] == bytes.fromhex("C5D9D4C1D7") and sek[4][5:80] == b"\x40" * 75 and sek[4][80:] == bytes(48), sek[4].hex()
        assert sek[6][:9] == bytes.fromhex("E5D6D3F1D4E4E3D6E2") and sek[6][76:80] == bytes.fromhex("F0F140E6"), sek[6].hex()
        assert sek[6][75] == (0x40 if typ == 1 else 0xF2)
        for i in range(26):
            if i not in (4, 6):
                assert sek[i] == b"\xE5" * 128, i


@gast
@pytest.mark.parametrize("typ,start", [(1, "mutos8k_ss77_8x512"), (2, "mutos8k_26x128_mfm"), (3, "cpa_ds80_5x1024_daten")])
def test_formatieren_mfm(tmp_path, typ, start):
    arbeit, ziel, txt = _lauf(tmp_path, "mfm%d" % typ, start, typ, "MFM")
    _pruefen(arbeit, ziel, txt, typ, {1: 494, 2: 608, 3: 1440}[typ], "mfm")


@gast
@pytest.mark.parametrize("typ,start", [(1, "mutos8k_26x128_fm"), (2, "mutos8k_26x128_fm")])
def test_formatieren_fm(tmp_path, typ, start):
    arbeit, ziel, txt = _lauf(tmp_path, "fm%d" % typ, start, typ, "FM")
    _pruefen(arbeit, ziel, txt, typ, 494 if typ == 1 else 608, "fm", check=(typ == 1))
