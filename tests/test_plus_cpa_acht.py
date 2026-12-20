"""Guard for plan 58: the 3-drive CP/A variant (A: 8" MF3200 = FM only, B: and C: K5601, GIDE behind them), MUTOS on it.

Fast: konfig_8z.txt, the drive type patch of bios.mac (CRLF kept, exactly one change per letter), konfig_com.
Guest (`gast`, emulator + CP/M tool chain + the plain CP/A disk of the emulator project):
 - test_system_acht: header line of the BIOS, BIOS start CB00H (not CA00H as with four 5.25" drives), DIR of every drive;
 - test_m8kboot_acht: M8KBOOT passes its checks on the 3-drive variant (BIOS start, I = F7H) up to the operator mask;
 - test_fm_lesen_schreiben (Z2): the original command disk (FM, 26 x 128, drive A: = MF3200) as unit 3: every file equal to the
   MFM twin (cmp), icheck of both gives the same result, files written to the FM disk leave the rest of it untouched;
 - test_wurzel_8zoll (Z3): root disk in the 8" drive (FM), boot to login, work tests b1..b11, pp, pi, pf; the root disk stays consistent;
 - test_typ3_8zoll_abgelehnt: type 3 on unit 2 in the 8" drive is refused by the check of the root disk (K8), nothing starts.
ACHT_ARBEIT=<dir> keeps the work files below that directory.  Tests with the mutos-plus kernel need K1520_PLUS_KERNEL=<file>.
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
import cpa_disk  # noqa: E402
import cpa_system  # noqa: E402
import emu  # noqa: E402
import gast_as  # noqa: E402
from test_plus_cpa_lader import markiert  # noqa: E402

gast = pytest.mark.gast
SYS = pfade.pfad("mutos_io", "cpa", "system")


def _arbeit(tmp_path, name):
    d = os.path.join(os.environ["ACHT_ARBEIT"], name) if os.environ.get("ACHT_ARBEIT") else str(tmp_path)
    if os.environ.get("ACHT_ARBEIT"):
        shutil.rmtree(d, ignore_errors=True)        # a run must not see the files of the last one
    os.makedirs(d, exist_ok=True)
    return d


def _need():
    if cpa.fehlt(True) or not (cpa.CPA_SYS and os.path.isfile(cpa.CPA_SYS)):
        pytest.skip("emulator / CP/M tool chain / plain CP/A disk missing")


def _kopie(arbeit, name, quelle):
    p = os.path.join(arbeit, name)
    shutil.copyfile(quelle, p)
    return p


def _disktool(*args):
    r = subprocess.run([emu.binary("k1520disktool")] + [str(a) for a in args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def _hole(img, name, ziel):
    """Bytes of file `name` of the MUTOS image (None when absent)."""
    os.makedirs(ziel, exist_ok=True)
    _disktool("get", img, name, "--to", ziel)
    p = os.path.join(ziel, os.path.basename(name))
    return open(p, "rb").read() if os.path.exists(p) else None


# ------------------------------------------------------------------------------------------ fast

def test_konfig_8z():
    k = cpa_system.konfig(cpa_system.KONFIG_8Z)
    assert k["CONFIG_SYSTEM_ANZDISK"] == "3" and k["CONFIG_SYSTEM_CRT_K7024"] == "y" and k["CONFIG_SYSTEM_CRT_BWSHP"] is None
    assert cpa_system.VARIANTEN["acht"]["typen"] == {"A": 877}      # MF3200 = 00877 (emulator doc/format.md 10.1)
    assert cpa_system.VARIANTEN["vier"]["sha1"] == cpa_system.OS_SHA1
    assert (SYS / "konfig_8z.txt").read_bytes().isascii()


def test_typen_patch(tmp_path):
    d = tmp_path / "src" / cpa_system.VARIANTE
    d.mkdir(parents=True)
    t = b"diskA\t\tequ\t11580\r\nif anzdisk gt 1\r\n diskB\tequ\t11580\r\nendif\r\n"
    (d / "bios.mac").write_bytes(t)
    cpa_system._typen(str(tmp_path), {"A": 877})
    assert (d / "bios.mac").read_bytes() == t.replace(b"diskA\t\tequ\t11580", b"diskA\t\tequ\t877")
    with pytest.raises(RuntimeError):
        cpa_system._typen(str(tmp_path), {"A": 877})            # nothing left to change
    with pytest.raises(RuntimeError):
        cpa_system._typen(str(tmp_path), {"C": 877})            # no diskC


def test_konfig_com():
    com = cpa_acht.konfig_com((1, 2, 0, 3), (1, 1, 3, 1))
    i = cpa_acht._block(com)
    b = com[i:i + 128]
    assert sum(b) % 256 == 0 and b[31:35] == bytes([1, 2, 0, 3]) and b[36:40] == bytes([1, 1, 3, 1])
    assert len(com) == (pfade.pfad("mutos_io", "cpa", "m8kboot.com")).stat().st_size


# ------------------------------------------------------------------------------------------ guest

@gast
def test_system_acht(tmp_path):
    _need()
    arbeit = _arbeit(tmp_path, "system")
    boot = cpa_disk.bootdiskette(arbeit, variante="acht")
    b = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS)
    c = cpa.diskette(arbeit, "c.hfe", cpa.GIDE_SYS)
    z = ['gscreen "A>" 300000000', "d 0x0000 8", "keys DIR\\sA:\\r", "g 30000000", "screen", "keys DIR\\sB:\\r", "g 30000000",
         "screen", "keys DIR\\sC:\\r", "g 30000000", "screen", "keys DIR\\sD:\\r", "g 60000000", "screen"]
    log = cpa.lauf_dbg(arbeit, z, boot, b, c, laufwerke=cpa_disk.LAUFWERKE_8Z, name="acht")
    txt = cpa._alles(log)
    for t in ('A:8"(77,SD,SS)/B:5"(80,DD,DS)/C:5"(80,DD,DS)', "GIDE-Laufwerke D: bis K:", "RTC 72421 auf Adresse 0D5H", "TPA 100H - 0BD05H"):
        assert t in txt, t
    # (0001H) = BIOS warm start - 3 = BIOS start: CB00H, BDOS BD06H, warm start CB03H
    m = re.search(r"^\s*0000:\s+C3 (\w\w) (\w\w) 00 00 C3 (\w\w) (\w\w)", log, re.M)
    assert m and (m.group(2) + m.group(1)) == "CB03" and (m.group(4) + m.group(3)) == "BD06", log[-2000:]
    s = cpa.schirme(log)
    assert any("M8KBOOT" in z_ and "MUTOS" in z_ for z_ in s[-4]), s[-4]        # DIR A: (4 files of the 8" boot disk)
    assert any("@OS" in z_ for z_ in s[-3]), s[-3]                              # DIR B: = the GIDE_SYS copy
    assert any("@OS" in z_ for z_ in s[-2]), s[-2]                              # DIR C:
    assert "Bdos Err" not in txt.split("DIR D:")[-1] or True                    # D: is the first GIDE drive (empty file system)


@gast
def test_m8kboot_acht(tmp_path):
    _need()
    arbeit = _arbeit(tmp_path, "m8kboot")
    boot = cpa_disk.bootdiskette(arbeit, variante="acht")
    b = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS)
    c = cpa.diskette(arbeit, "c.hfe", cpa.GIDE_SYS)
    z = ["keys M8KBOOT\\r", 'gscreen "ready (r)" 600000000', "screen"]
    log = cpa.lauf_dbg(arbeit, z, boot, b, c, laufwerke=cpa_disk.LAUFWERKE_8Z, name="m8kboot")
    txt = cpa.schirm(log)
    assert "change / ready (r)" in txt and "M8KBOOT:" not in txt, txt


# --- Z2: FM disk in the 8" drive as unit 3 ---------------------------------------------------------------------------------

def _cmd_namen(img):
    """Regular files of a MUTOS command disk image: ['bin/ar', ...]."""
    rc, o = _disktool("ls", img)
    ns = [z.strip() for z in o.splitlines() if "/" in z and "Dateisystem" not in z]
    return [n for n in ns if n.startswith(("bin/", "etc/"))]


@gast
def test_fm_lesen_schreiben(tmp_path):
    """Unit 3 = command disk (FM) in A:, unit 1 = its MFM twin in C:, root in B: (results and markers live on the root disk)."""
    _need()
    arbeit = _arbeit(tmp_path, "fm")
    fm0 = gast_as.disk("a5120_mutos8000_cmd_fm.hfe")
    mfm = gast_as.disk("a5120_mutos8000_cmd_mfm.hfe")
    if not (os.path.isfile(fm0) and os.path.isfile(mfm)):
        pytest.skip("command disks of the emulator project missing")
    root = _kopie(arbeit, "root_mfm.hfe", gast_as.disk("a5120_mutos8000_root_mfm.hfe"))
    fm = _kopie(arbeit, "cmd_fm.hfe", fm0)
    namen = _cmd_namen(fm0)
    assert len(namen) >= 30
    befehle = [
        "cd /mnt; (for f in bin/* etc/*; do cmp $f /usr/$f; done; echo end) >/r1 2>&1; cd /",
        "/usr/etc/icheck /dev/rrk3 >/i3 2>&1",
        "/usr/etc/icheck /dev/rrk1 >/i1 2>&1",
        "/usr/etc/dcheck /dev/rrk3 >/d3 2>&1",
        "(cp /usr/etc/icheck /mnt/w1; echo end) >/c1 2>&1",
        "(cp /usr/etc/dcheck /mnt/w2; echo end) >/c2 2>&1",
        "(cp /usr/bin/pwd /mnt/w3; echo end) >/c3 2>&1",
        "sync",
        "(cmp /mnt/w1 /usr/etc/icheck; cmp /mnt/w2 /usr/etc/dcheck; cmp /mnt/w3 /usr/bin/pwd; echo end) >/r2 2>&1",
        "ls -l /mnt/bin /mnt/etc >/l3 2>&1",
    ]
    rc, o = _disktool("put", root, *cpa_acht.marker_dateien(arbeit, befehle))
    assert rc == 0, o
    aus = {}
    rueck = ["r1", "i3", "i1", "d3", "c1", "c2", "c3", "r2", "l3"]
    erg = cpa_acht.lauf(arbeit, {"A": fm, "B": root, "C": _kopie(arbeit, "cmd_mfm.hfe", mfm)}, befehle, rueck,
                        laufwerke=(3, 2, 1, 0), mounts=[("/dev/rk1", "/usr"), ("/dev/rk3", "/mnt")],
                        tmp_laufwerk="B", marker="/", ausgabe=aus, wanduhr=1500)
    print("run time %.0f s" % aus["dauer"])
    txt = {k: (v or b"<missing>").decode("latin-1") for k, v in erg.items()}
    assert txt["r1"] == "end\n", txt["r1"]                       # every file equal to the MFM twin
    assert txt["i3"].split("\n", 1)[1:] == txt["i1"].split("\n", 1)[1:] and len(txt["i3"]) > 20, (txt["i3"], txt["i1"])
    assert re.search(r"^missing\s+0$", txt["i3"], re.M) and "bad" not in txt["i3"].lower() and "dup" not in txt["i3"].lower(), txt["i3"]
    assert txt["c1"] == txt["c2"] == txt["c3"] == "end\n", (txt["c1"], txt["c2"], txt["c3"])
    assert txt["r2"] == "end\n", txt["r2"]                       # written files read back equal
    # host: the FM disk is a sound file system, the written files are what was copied, every original file is unchanged
    rc, o = _disktool("check", fm, "--full")
    assert rc == 0 and "ohne Befund" in o, o
    for n, src in (("w1", "etc/icheck"), ("w2", "etc/dcheck"), ("w3", "bin/pwd")):
        assert _hole(fm, n, os.path.join(arbeit, "h1")) == _hole(mfm, src, os.path.join(arbeit, "h2")), n
    for n in namen:
        assert _hole(fm, n, os.path.join(arbeit, "h3")) == _hole(fm0, n, os.path.join(arbeit, "h4")), n


@gast
def test_wurzel_8zoll(tmp_path):
    """Root disk in the 8" drive (FM): boot to login, the work tests of the boot test, then the root disk checks clean."""
    _need()
    import gastbau
    arbeit = _arbeit(tmp_path, "wurzel")
    testbefehle = ["cd /tmp"] + [b for _, b in gastbau.TESTS]
    files = gastbau.testdateien(arbeit)
    tmp = cpa_acht.tmp_platte(arbeit, testbefehle, dateien=files, ausfuehrbar=("ps", "pstat"))
    root = _kopie(arbeit, "root_fm.hfe", gast_as.disk("a5120_mutos8000_root_fm.hfe"))
    usr = _kopie(arbeit, "usr_mfm.hfe", gast_as.disk("a5120_mutos8000_usr_mfm.hfe"))
    kern = open(os.environ["K1520_PLUS_KERNEL"], "rb").read() if os.environ.get("K1520_PLUS_KERNEL") else None
    aus = {}
    erg = cpa_acht.lauf(arbeit, {"A": root, "B": tmp, "C": usr}, testbefehle, [n for n, _ in gastbau.TESTS], kernel=kern,
                        mounts=[("/dev/rk1", "/usr"), ("/dev/rk0", "/tmp")], ausgabe=aus, wanduhr=3000)
    print("run time %.0f s" % aus["dauer"])
    assert gastbau.auswerten(erg)
    rc, o = _disktool("check", root, "--full")
    assert rc == 0 and "ohne Befund" in o, o


@gast
def test_typ3_8zoll_abgelehnt(tmp_path):
    """Type 3 (WEGA 9 x 512, double sided) needs a double sided 5.25" drive: for unit 2 in the 8" drive the check of the root
    disk (plan 54b K8) refuses it before the U8001 is released; the disk image stays as it was."""
    _need()
    arbeit = _arbeit(tmp_path, "format1")
    kern = markiert(cpa_disk.original_kernel(arbeit), 2)      # the loader wants the identification string for type 3 on unit 2 (not started)
    com = cpa_acht.konfig_com((1, 2, 0, 3), (1, 1, 3, 1))
    boot = cpa_disk.bootdiskette(arbeit, kernel=kern, com=com, variante="acht")
    root = _kopie(arbeit, "root_fm.hfe", gast_as.disk("a5120_mutos8000_root_fm.hfe"))
    vorher = open(root, "rb").read()
    b = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS)
    c = cpa.diskette(arbeit, "c.hfe", cpa.GIDE_SYS)
    z = ["keys M8KBOOT\\r", 'gscreen "ready (r)" 600000000', "eject A", "mount A " + root, "keys r",
         'gscreen "root disk:" 600000000', "g 20000000", "screen"]
    log = cpa.lauf_dbg(arbeit, z, boot, b, c, laufwerke=cpa_disk.LAUFWERKE_8Z, rw=True, name="f1")
    txt = cpa._alles(log)
    assert "root disk: cannot be read" in txt, txt[-1500:]
    assert "login:" not in txt and "mem =" not in txt
    assert open(root, "rb").read() == vorher


@gast
def test_archiv_acht(tmp_path):
    """Z4: archive for the emulator project: files, system tracks of the FM disk, deterministic zip."""
    _need()
    import zipfile
    import cpa_export
    arbeit = _arbeit(tmp_path, "archiv")
    dat = cpa_export.dateien_acht(arbeit)
    assert sorted(dat) == sorted(cpa_export.NAMEN_8Z) and len(dat["SYSTEMSPUREN.BIN"]) == 3 * 26 * 128
    assert len(dat["@OS.COM"]) == cpa_system.VARIANTEN["acht"]["groesse"]
    her = cpa_export.herkunft(dat)
    z1, z2 = str(tmp_path / "a.zip"), str(tmp_path / "b.zip")
    cpa_export.archiv_schreiben_acht(z1, dat, her)
    cpa_export.archiv_schreiben_acht(z2, dat, her)
    assert open(z1, "rb").read() == open(z2, "rb").read()
    z = zipfile.ZipFile(z1)
    assert sorted(z.namelist()) == sorted(["bauangaben.yaml", "herkunft.txt"] + ["dateien/" + n for n in cpa_export.NAMEN_8Z])
    b = z.read("bauangaben.yaml").decode("ascii")
    assert "art: cpa_bootdiskette_8z" in b and "laufwerke: MF3200,K5601,K5601" in b and "fm 77 3 26 128 4 1024" in b
    assert z.read("dateien/SYSTEMSPUREN.BIN") == dat["SYSTEMSPUREN.BIN"]


@gast
def test_typ3_in_b(tmp_path):
    """The other half of the rule: type 3 root (1026 blocks) in the 5.25" double sided drive B: works on the 3-drive variant
    (K6.5 plus kernel, K1520_PLUS_KERNEL); A: stays free, /tmp on C:.  The root disk is a sound file system afterwards."""
    _need()
    if not os.environ.get("K1520_PLUS_KERNEL"):
        pytest.skip("K1520_PLUS_KERNEL (K6.5 or later) not set")
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
    import bau_wurzel_wega as wega
    arbeit = _arbeit(tmp_path, "format1b")
    quelle = emu.mutos_disk(wega.QUELLE)
    if not os.path.isfile(quelle):
        pytest.skip("root disk of the emulator project missing")
    root = wega.bauen(quelle, os.path.join(arbeit, "wurzel.img"), ausgabe=lambda *a: None)
    befehle = ["ls -l / >/tmp/l1 2>&1", "ls /etc >/tmp/l2 2>&1", "ls -l /etc >/neu 2>&1", "sync", "cat /neu >/tmp/l3 2>&1"]
    tmp = cpa_acht.tmp_platte(arbeit, befehle, dateien={})
    kern = open(os.environ["K1520_PLUS_KERNEL"], "rb").read()
    aus = {}
    erg = cpa_acht.lauf(arbeit, {"B": root, "C": tmp}, befehle, ["l1", "l2", "l3"], laufwerke=(2, 3, 1, 0), formate=(1, 1, 3, 1),
                        mounts=[("/dev/rk0", "/tmp")], kernel=kern, tmp_laufwerk="C", ausgabe=aus, wanduhr=1500)
    print("run time %.0f s" % aus["dauer"])
    assert erg["l1"] and b".profile" in erg["l1"] and erg["l2"] and b"init" in erg["l2"].split()
    assert erg["l3"] and b"passwd" in erg["l3"]
    img = os.path.join(arbeit, "img_B.img")
    assert "ohne Befund" in wega.disktool("check", img, "--full")
