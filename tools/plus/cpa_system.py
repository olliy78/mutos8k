#!/usr/bin/env python3
"""Build the MUTOS CP/A variant (4 floppies A:-D:, GIDE from E:, RTC) in a fresh copy of the CPA_Workbench (plan 48 C2.2); stdlib only.

The Workbench (env CPA_WORKBENCH, default ~/projects/CPA_Workbench) is only READ.  Every build takes its commit WB_STAND (with CPA_WORKBENCH set: that tree as it is) and copies it afresh to <arbeit>/wb/
(its builder skips up-to-date targets, so a reused copy would hide changes) and never starts the GUI (cpa_workbench.py).
The settings that differ from the variant default are in mutos_io/cpa/system/konfig.txt.

API:
  os_com(arbeit)          returns the bytes of @OS.COM (checks size/SHA-1): from the store work/cpaablage, else built
  systemdiskette(arbeit)  boot disk <arbeit>/sys4.hfe = copy of cpa.GIDE_SYS with the new @OS.COM; returns the path
  systemdiskette_8z(arbeit)  8" FM boot disk <arbeit>/sys8.hfe of the 3-drive variant (plan 58; A: MF3200, B:/C: K5601)
  pruefen(arbeit)         builds and boots it; returns (all ok, report lines)
Command line: cpa_system.py bauen|pruefen --arbeit DIR [--variante vier|acht] (acht: bauen only; plan 58 variant, see systemdiskette_8z).  Exit 77 when Workbench, emulator or tool chain is missing.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import hashlib
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
import cpa  # noqa: E402
import emu  # noqa: E402

SKIP = 77
REPO_HIER = os.path.dirname(os.path.dirname(HIER))
REPO = emu.repo()
KONFIG = pfade.ort("mutos_io", "cpa", "system", "konfig.txt")
KONFIG_8Z = pfade.ort("mutos_io", "cpa", "system", "konfig_8z.txt")
VARIANTE = "gide_a5120"
WB_STAND = "0045dc6"                    # Workbench commit the SHA-1 below was measured with
OS_SHA1 = "97bbdca995953cc928e5b09cc0d3ae32d9a2ef45"
OS_GROESSE = 16768
FRIST = 900                             # seconds per command of the build
# Second system variant (plan 58): A: = 8" MF3200 (FM only, BIOS type 00877), B:, C: = K5601, anzdisk = 3.
# The drive types are literals in bios.mac (diskA equ 11580 ...), not Workbench options, so the build patches the copy.
# SHA-1/size measured 2026-12-09 (Workbench 0045dc6; two builds gave the same SHA-1).
VARIANTEN = {
    "vier": dict(konfig=KONFIG, typen={}, sha1=OS_SHA1, groesse=OS_GROESSE),
    "acht": dict(konfig=KONFIG_8Z, typen={"A": 877}, sha1="30f29b0ecfecd9a79a21d9914b3c01805ddaf0ec", groesse=16896),
    # plan 51 P6 (startable hard disk): "vier" with the CP/A cold start command (macro coldcm of bios.mac) set; CP/A runs it once
    # after power on / reset
    "vier-m8k": dict(konfig=KONFIG, typen={}, kommando="M8KBOOT WAIT", sha1="2dc400f1445bd663a5481fd83d26fd3727658014", groesse=OS_GROESSE),
}
KOPIE = ("src", "config", "prebuilt", "tools", "additions", "diskdefs", "cpaFormates.cfg")


class Fehlt(Exception):
    """Workbench, emulator or tool chain missing (callers exit 77 / skip)."""


def workbench():
    return os.path.abspath(os.path.expanduser(os.environ.get("CPA_WORKBENCH") or "~/projects/CPA_Workbench"))


def konfig(pfad=KONFIG):
    """konfig.txt -> {KEY: value or None (empty value = option not set)}."""
    d = {}
    with open(pfad, encoding="ascii") as f:
        for z in f:
            z = z.split("#", 1)[0].strip()
            if z:
                k, _, v = z.partition("=")
                d[k.strip()] = v.strip() or None
    return d


def _stand(wb):
    r = subprocess.run(["git", "-C", wb, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _auspacken(wb0, wb):
    """The commit WB_STAND of the Workbench into wb -> True; False when its repository does not have it.  The working tree is not
    used: somebody may be changing it while a long test run builds its boot disks (happened 2026-12-30)."""
    r = subprocess.run(["git", "-C", wb0, "archive", "--format=tar", WB_STAND], capture_output=True)
    if r.returncode:
        return False
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        tar.extractall(wb, filter="data")
    return True


def _baue(arbeit, variante="vier"):
    """Fresh copy + build; returns (path of @os.com, report lines).  variante: key of VARIANTEN."""
    v = VARIANTEN[variante]
    wb0 = workbench()
    if not os.path.isfile(os.path.join(wb0, "tools", "cpa_builder.py")):
        raise Fehlt("CPA_Workbench not found: " + wb0)
    if not emu.cpm_bau().werkzeugkette_da():
        raise Fehlt("CP/M tool chain (CPA_TOOLS) missing")
    rep = []
    wb = os.path.join(os.path.abspath(arbeit), "wb")
    shutil.rmtree(wb, ignore_errors=True)
    os.makedirs(wb)
    fest = not os.environ.get("CPA_WORKBENCH") and _auspacken(wb0, wb)
    if not fest and _stand(wb0) != WB_STAND:
        rep.append("WARNUNG Workbench at %s, expected %s" % (_stand(wb0), WB_STAND))
    for n in () if fest else KOPIE:
        s = os.path.join(wb0, n)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(wb, n), symlinks=True)
        elif os.path.exists(s):
            shutil.copy2(s, wb)
    cwd = os.getcwd()
    os.chdir(wb)        # patch_mac.py works with relative paths
    try:
        spec = importlib.util.spec_from_file_location("cpa_builder", os.path.join(wb, "tools", "cpa_builder.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        run = m.CPABuilder._run         # its limit of 120 s per command is too short on a loaded machine
        run.__defaults__ = tuple(FRIST if x == 120 else x for x in run.__defaults__)
        b = m.CPABuilder(wb)
        cfgp = os.path.join(wb, ".config")      # our own, never the one of the Workbench (other variant)
        with open(cfgp, "w") as f:
            f.write("CONFIG_VARIANT_%s=y\n" % VARIANTE)
        b.run_patch_mac(cfgp, VARIANTE, "extract")      # values from setup.mac
        cfg = b.load_config(cfgp)
        cfg.update(konfig(v["konfig"]))
        b.save_config(cfg, cfgp)
        b.run_patch_mac(cfgp, VARIANTE, "patch")        # back into setup.mac
        _typen(wb, v["typen"])
        if v.get("kommando"):
            _kommando(wb, v["kommando"])
        b.build_os(cfg)
    finally:
        os.chdir(cwd)
    p = os.path.join(wb, "build", "@os.com")
    if not os.path.isfile(p):
        raise RuntimeError("build produced no @os.com")
    return p, rep


def _typen(wb, typen):
    """Set the drive type literals of bios.mac in the copy: {'A': 877} -> 'diskA equ 877' (BIOS drive type code, format.md 10.1).

    Only the first (unconditional) definition of diskA is a plain `diskA equ <n>`; B:..D: sit in `if anzdisk gt n` blocks
    and are replaced the same way (every occurrence of `diskX equ 11580`).  Exactly one change per letter is required."""
    p = os.path.join(wb, "src", VARIANTE, "bios.mac")
    with open(p, encoding="latin-1", newline="") as f:  # keep CRLF (M80)
        t = f.read()
    for buchstabe, code in typen.items():
        t, n = re.subn(r"(?im)^(disk%s[ \t]+equ[ \t]+)11580\b" % buchstabe, r"\g<1>%d" % code, t)
        if n != 1:
            raise RuntimeError("bios.mac: expected one 'disk%s equ 11580', found %d" % (buchstabe, n))
    with open(p, "w", encoding="latin-1", newline="") as f:
        f.write(t)


def _kommando(wb, text):
    """Set the cold start command of bios.mac in the copy: 'kltbef: db 0' (no command) -> "db 'TEXT',0".  The field keeps its
    127 bytes (the macro fills up with `ds`).  Exactly one change is required."""
    p = os.path.join(wb, "src", VARIANTE, "bios.mac")
    with open(p, encoding="latin-1", newline="") as f:
        t = f.read()
    t, n = re.subn(r"(?m)^(kltbef:[ \t]+db[ \t]+)0\b", r"\g<1>'%s',0" % text, t)
    if n != 1:
        raise RuntimeError("bios.mac: expected one 'kltbef: db 0', found %d" % n)
    with open(p, "w", encoding="latin-1", newline="") as f:
        f.write(t)


def ablage(sha1):
    """File of a finished @OS.COM: work/cpaablage/<sha1>.  Every guest session boots from one and used to build it anew."""
    return os.path.join(os.environ.get("MUTOS_CPAABLAGE") or os.path.join(REPO_HIER, "work", "cpaablage"), sha1)


def _aus_ablage(v):
    """The stored bytes when they have the pinned size and SHA-1 (so an entry can never be stale or damaged), else None."""
    if not v["sha1"] or os.environ.get("CPA_WORKBENCH") or os.environ.get("MUTOS_ABLAGE") == "0":
        return None
    try:
        with open(ablage(v["sha1"]), "rb") as f:
            b = f.read()
    except OSError:
        return None
    return b if len(b) == v["groesse"] and hashlib.sha1(b).hexdigest() == v["sha1"] else None


def _in_ablage(sha1, b):
    p = ablage(sha1)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open("%s.%d" % (p, os.getpid()), "wb") as f:
            f.write(b)
        os.replace("%s.%d" % (p, os.getpid()), p)
    except OSError:
        pass                    # only a store


def os_com(arbeit, variante="vier", neu=False):
    """The bytes of @OS.COM; neu: build it in any case (the check of the build itself)."""
    v = VARIANTEN[variante]
    b = None if neu else _aus_ablage(v)
    if b is not None:
        os.makedirs(arbeit, exist_ok=True)
        return b
    p, _ = _baue(arbeit, variante)
    with open(p, "rb") as f:
        b = f.read()
    h = hashlib.sha1(b).hexdigest()
    if v["sha1"] is None:
        print("NOTE variant %s: %d bytes, SHA-1 %s (not pinned yet)" % (variante, len(b), h), file=sys.stderr)
    elif h != v["sha1"] or len(b) != v["groesse"]:
        raise RuntimeError("@OS.COM differs: %d bytes, SHA-1 %s (expected %d, %s)" % (len(b), h, v["groesse"], v["sha1"]))
    else:
        _in_ablage(h, b)
    return b


def systemdiskette(arbeit, neu=False):
    """Boot disk <arbeit>/sys4.hfe: the system tracks hold the fixed loader, @OS.COM comes from the file system (c1_8 sec.3)."""
    b = os_com(arbeit, neu=neu)
    return cpa.diskette(arbeit, "sys4.hfe", cpa.GIDE_SYS, {"@OS.COM": b})


def systemdiskette_8z(arbeit):
    """Boot disk <arbeit>/sys8.hfe of the 3-drive variant (plan 58 Z1): an 8" FM disk (77 tracks, 3 x 26 x 128 system tracks, then 4 x 1024).

    The system tracks of an FM disk differ from the MFM ones (track 1 carries a copy of the loader with the DPB values of the
    format), so they are NOT taken from the GIDE disk: CPABCGEN of the emulator's CP/A disk writes them (measured 2026-12-09:
    the stock MFM tracks make the UL4 loader stop with `BOOT > X`).  Steps in the emulator (plain CP/A, no GIDE):
    OSCOMB8 (BIOS with B: = MF3200), `CPABCGEN B: OS8Z.COM` on an empty FM template in B:; OS8Z.COM = our @OS.COM of variant 'acht'.
    The result keeps @OS.COM = our BIOS."""
    arbeit = os.path.abspath(arbeit)
    if cpa.fehlt(werkzeug=True) or not (cpa.CPA_SYS and os.path.isfile(cpa.CPA_SYS)):
        raise Fehlt("emulator, CP/M tool chain or the plain CP/A disk missing")
    b = os_com(arbeit, "acht")
    ref = cpa.diskette(arbeit, "ref8.hfe", cpa.CPA_SYS, {"OS8Z.COM": b})
    vorlage = os.path.join(arbeit, "sys8.hfe")
    # 8" FM template: 77 cylinders, 3 system cylinders 26 x 128, data 4 x 1024 (format fm_ss77_3t26x128-4x1024)
    r = subprocess.run([emu.binary("mk_disk_template"), vorlage, "fm", "77", "3", "26", "128", "4", "1024"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("mk_disk_template: " + r.stdout + r.stderr)
    zeilen = ["keys OSCOMB8\\r", 'gscreen "TPA ist OK" 300000000', "g 20000000",
              "keys CPABCGEN\\sB:\\sOS8Z.COM\\r", "g 60000000", "screen"]
    log = cpa.lauf_dbg(arbeit, zeilen, ref, vorlage, gide=False, rw=True, laufwerke="K5601,MF3200,MF6400", name="sys8")
    if not re.search(r"^\s*\|OK\s", cpa.schirm(log) + "\n", re.M) and "OK" not in cpa.schirm(log).split("OS8Z.COM")[-1]:
        raise RuntimeError("CPABCGEN did not report OK:\n" + cpa.schirm(log))
    return vorlage


def _bau_oder_skip(arbeit):
    if cpa.fehlt(werkzeug=True):
        raise Fehlt("emulator or CP/M tool chain missing")
    return systemdiskette(arbeit, neu=True)


def pruefen(arbeit):
    """Build, boot with four floppies and check header, DIR E:, RTC; returns (all ok, report lines)."""
    arbeit = os.path.abspath(arbeit)
    wb0 = workbench()
    vorher = subprocess.run(["git", "-C", wb0, "status", "--porcelain"], capture_output=True, text=True).stdout
    sysd = _bau_oder_skip(arbeit)
    rep, ok = [], True
    rep.append("@OS.COM %d bytes, SHA-1 %s" % (OS_GROESSE, OS_SHA1))
    ok &= cpa._ok("SHA-1 equal", True, rep)
    # B: C: D: only need to be readable; the plain GIDE boot disk twice stands in for them (no MUTOS disks needed)
    b = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS)
    c = cpa.diskette(arbeit, "c.hfe", cpa.GIDE_SYS)
    d = cpa.diskette(arbeit, "d.hfe", cpa.GIDE_SYS)
    log = _lauf(arbeit, sysd, b, c, d, ["DIR E:"])
    txt = cpa._alles(log)
    for t in ("A:5\"(80,DD,DS)/B:", "C:5\"(80,DD,DS)/D:5\"(80,DD,DS)", "GIDE-Laufwerke E: bis L:", "RTC 72421 auf Adresse 0D5H"):
        ok &= cpa._ok("header: " + t, t in txt, rep)
    ok &= cpa._ok("TPA 100H - 0BC05H", "0BC05H" in txt, rep)
    ok &= cpa._ok("DIR E: lists @OS", re.search(r"@OS\b", txt.split("DIR E:")[-1]) is not None, rep)
    for z in txt.splitlines():
        if "GIDE-CP/A" in z or "Disketten:" in z or "GIDE-Modul" in z or "RTC 72421" in z:
            rep.append("  kopf: " + z.strip())
    # clock: two samples of the RTC registers in RAM at 0050H, seconds must advance
    w = _uhr(arbeit, sysd, b, c, d)
    rep.append("  uhr: " + w[0] + " -> " + w[1])
    ok &= cpa._ok("clock runs", w[0] != w[1] and "?" not in w[0] + w[1], rep)
    nachher = subprocess.run(["git", "-C", wb0, "status", "--porcelain"], capture_output=True, text=True).stdout
    ok &= cpa._ok("Workbench git status unchanged", vorher == nachher, rep)
    return bool(ok), rep


def _lauf(arbeit, sysd, b, c, d, zeilen):
    return cpa.lauf(arbeit, zeilen, sysd, b, c, d, laufwerke="K5601,K5601,K5601,K5601")


def _uhr(arbeit, sysd, b, c, d):
    """Two `d 0x0050 3` dumps; returns the two byte strings."""
    log = cpa.lauf_dbg(arbeit, ["d 0x0050 3", "g 100000000", "d 0x0050 3", "g 100000000", "d 0x0050 3"], sysd, b, c, d,
                       laufwerke="K5601,K5601,K5601,K5601", name="uhr")
    werte = re.findall(r"^\s*0*50[: ]+((?:[0-9A-Fa-f]{2} ?){3})", log, re.M)
    werte = [w.strip() for w in werte]
    if len(werte) < 2:
        return ["?", "?"]
    return [werte[0], werte[-1]]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("bauen", "pruefen"))
    ap.add_argument("--arbeit", required=True, help="work folder, e.g. /tmp/mplus/c2_2")
    ap.add_argument("--variante", choices=("vier", "acht", "vier-m8k"), default="vier",
                    help="vier = 4 x K5601 (default); acht = A: 8 inch MF3200 + B:/C: K5601 (plan 58; bauen only); "
                         "vier-m8k = vier, CP/A runs `M8KBOOT WAIT` at the cold start (plan 51 P6; @OS.COM only, bauen only)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "bauen":
            if a.variante == "vier-m8k":
                os_com(a.arbeit, a.variante, neu=True)
                print("built", os.path.join(os.path.abspath(a.arbeit), "wb", "build", "@os.com"))
                return 0
            if a.variante == "acht":
                print("built", systemdiskette_8z(a.arbeit))
                return 0
            p = _bau_oder_skip(a.arbeit)
            print("built", p)
            return 0
        ok, rep = pruefen(a.arbeit)
    except Fehlt as e:
        print("SKIP:", e)
        return SKIP
    print("\n".join(rep))
    print("PRUEFEN", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
