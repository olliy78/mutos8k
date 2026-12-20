"""Guard for plan 54c K9.1..K9.5: disk types 1/2/3 in the loader, the measured addresses of the kernel image, the identification string
of the kernel (K9.3), the swap patch of the original kernel (K9.4), the boot message and `uname` (K9.5).

Fast: the source of the loader and of mutoscpa know the types 1..3 only; the patch block defaults are type 1.
Guest (`gast`), over CP/A:
 - K9.1 (b): after `M8KBOOT K` EM segment 0 holds the kernel file byte for byte, so file offset == address; swplo/nswap of the
   original kernel are at 8884H/8888H (250, 244), those of a mutos-plus kernel (K1520_PLUS_KERNEL) at the offset of its pattern;
 - K9.2/K9.3: which capability of the kernel (identification string at 023EH, kernel/h/m8kc.h) a type needs: type 3 on a data unit
   >= 1, type 3 on the root unit >= 2, type 2 on the root unit: none for the original kernel (it is patched), 2 or more for a
   mutos-plus kernel; the types 0 and 4 and up are refused (test_plus_cpa_k5.py::test_unbekannter_typ);
 - K9.3: the loader reads the string from the first 4 KB piece (no search) and hands capability and "swap area follows the type" to
   mutoscpa in CFGTAB+16/+17;
 - K9.4: original kernel, root on type 2: swplo/nswap 250/244 -> 352/256 in the EM copy (checked values only), swap measured;
 - K9.5: the boot message and `uname` print the string of the kernel file.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re

import pytest

from conftest import PROJECT_ROOT

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k66 import MELDUNG, _datei
import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
from test_plus_cpa_lader import CPA, KENN_ADR, _bytes_hinter, _com, _kernel, _lauf, _need, _release_adr, cpa, kennung, markiert

gast = pytest.mark.gast
SWAP_MUSTER = bytes.fromhex("000000FA00F4")         # swplo 250 (long), nswap 244 in the data of the kernel
SWAP_NEU = bytes.fromhex("000001600100")            # swplo 352, nswap 256 (the patch of M8KBOOT, K9.4)
CFGTAB = 0xA286                                     # CFGTAB of mutoscpa (checked by build.py --check); +16 capability, +17 swap flag


def test_quelle_typen():
    boot = (CPA / "src" / "m8kboot.mac").read_text(encoding="ascii")
    cfg = (CPA / "src" / "m8kcfg.mac").read_text(encoding="ascii")
    scpa = (CPA / "src" / "mutoscpa.mac").read_text(encoding="ascii")
    assert "CB\t1\t\t; 36..39: disk type per unit (1 = 26x128)" in boot
    assert "DEFB\t0FFH,0FFH,0FFH,0FFH,0,1,1,1,1" in cfg
    assert re.search(r"^CFGTAB:\n\tDB\t0FFH,0FFH,0FFH,0FFH\n\tDB\t00H\n\tDB\t01H,01H,01H,01H", scpa, re.M)
    for n in (1, 2, 3):
        assert "PL_FMTID" in scpa and re.search(r"^SWPLO%d\s+EQU" % n, scpa, re.M)


def test_patchblock_standard_typ1():
    com = _com()
    i = com.index(b"M8KCFG")
    assert list(com[i + 36:i + 40]) == [1, 1, 1, 1]


# -------------------------------------------------------------------------- K9.1: address == file offset

def _plus():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    with open(datei, "rb") as f:
        return f.read()


@gast
@pytest.mark.parametrize("welcher", ["original", "plus"])
def test_adresse_gleich_dateioffset(tmp_path, welcher):
    """K9.1 (b): EM segment 0 after the load == the file; swplo/nswap sit at the address of the file offset."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit) if welcher == "original" else _plus()
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern},
                ["keys M8KBOOT\\sK\\r", "b 0x%04X" % _release_adr(), "g 80000000",
                 "save %s/em0.bin em:0 %d" % (arbeit, len(kern)), "screen"])
    assert re.search(r"bp.*PC=%04X" % _release_adr(), log, re.I), cpa.schirm(log)
    with open(os.path.join(arbeit, "em0.bin"), "rb") as f:
        em = f.read()
    assert em == kern
    assert kern.count(SWAP_MUSTER) == 1
    adr = kern.index(SWAP_MUSTER)
    if welcher == "original":
        assert adr == 0x8884, hex(adr)          # swplo 8884H, nswap 8888H (tools/disks/mutos_patch.py)
    print("%s: swplo at %04XH, nswap at %04XH (file offset == EM address)" % (welcher, adr, adr + 4))




# -------------------------------------------------------------------------- K9.2/K9.3: capability per type

def _versuche(tmp_path, typen, kerneldatei, angenommen):
    arbeit = str(tmp_path)
    halt = _release_adr()
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(typen, (0xFF,) * 4), "MUTOS.SYS": kerneldatei},
                ["b 0x%04X" % halt, "keys M8KBOOT\\sK\\r", "g 100000000", "screen"])
    erreicht = re.search(r"bp.*PC=%04X" % halt, log, re.I) is not None
    assert erreicht == angenommen, cpa.schirm(log)
    assert angenommen or MELDUNG in cpa.schirm(log)


def _kern_mit(kap):
    """Synthetic kernel file (filler, so no swap values to patch) with the capability `kap` (None: no identification string)."""
    return _datei(b"" if kap is None else kennung(kap), KENN_ADR)


@gast
@pytest.mark.parametrize("typen,kap,angenommen", [
    ((1, 1, 2, 1), None, True),     # original kernel: the loader tries to patch the swap area (nothing to patch in the filler)
    ((1, 1, 2, 1), 1, False),       # capability 1 does not move the swap area of a type 2 root
    ((1, 1, 2, 1), 2, True), ((1, 1, 2, 1), 9, True),
    ((1, 1, 3, 1), None, False), ((1, 1, 3, 1), 1, False), ((1, 1, 3, 1), 2, True),
    ((1, 1, 1, 2), None, True), ((1, 2, 1, 1), None, True),          # type 2 on a data unit: any kernel
    ((1, 1, 1, 3), None, False), ((1, 1, 1, 3), 1, True), ((1, 1, 1, 3), 2, True),
    ((1, 1, 2, 3), None, False), ((1, 1, 2, 3), 1, False), ((1, 1, 2, 3), 2, True),
], ids=lambda v: str(v).replace(" ", ""))
def test_faehigkeit_je_typ(tmp_path, typen, kap, angenommen):
    """Capability digit of the identification string against the disk types (the loader stops before the U8001 starts)."""
    _need()
    _versuche(tmp_path, typen, _kern_mit(kap), angenommen)


# -------------------------------------------------------------------------- K9.3/K9.4: flags for mutoscpa, swap patch

def _original_ohne_altwert(kern):
    k = bytearray(kern)
    k[0x8887] ^= 1                          # swplo 251: not the pattern of the original kernel
    return bytes(k)


@gast
@pytest.mark.parametrize("fall", ["orig_typ1", "orig_typ2", "orig_typ2_fremd", "orig_typ2_datendisk", "plus_typ1", "plus_typ2",
                                  "plus_typ3", "kap1_typ1"])
def test_cfgtab_und_patch(tmp_path, fall):
    """Full mode up to 9000H: CFGTAB+16 = capability of the kernel (0 = original), CFGTAB+17 = 1 when the swap area follows the type
    (mutos-plus kernel, or original kernel patched); EM segment 0 == the kernel file, except the six bytes of swplo/nswap that the
    loader patches for an original kernel with the root on type 2 (only when the old values 250/244 are there)."""
    _need()
    arbeit = str(tmp_path)
    orig = _kernel(arbeit)
    typen, kern, soll, patch = {
        "orig_typ1": ((1, 1, 1, 1), orig, (0, 0), False),
        "orig_typ2": ((1, 1, 2, 1), orig, (0, 1), True),
        "orig_typ2_fremd": ((1, 1, 2, 1), _original_ohne_altwert(orig), (0, 0), False),
        "orig_typ2_datendisk": ((1, 2, 1, 2), orig, (0, 0), False),
        "kap1_typ1": ((1, 1, 1, 1), markiert(orig, 1), (1, 1), False),
    }.get(fall) or (None,) * 4
    if typen is None:                                   # the mutos-plus kernel
        kern = _plus()
        typ = int(fall[-1])
        typen, soll, patch = (1, 1, typ, 1), (kern[KENN_ADR:KENN_ADR + 24].split(b"\0")[0][-1] - 0x30, 1), False
    arbeit_ = os.path.join(arbeit, "lauf")
    log = _lauf(arbeit_, {"M8KBOOT.COM": _konfig(typen, (0xFF,) * 4), "MUTOS.SYS": kern},
                ["keys M8KBOOT\\r", "b 0x9000", "g 80000000", "d 0x%04X 2" % (CFGTAB + 16),
                 "save %s/em0.bin em:0 %d" % (arbeit_, len(kern)), "screen"])
    assert re.search(r"bp.*PC=9000", log), cpa.schirm(log)
    assert tuple(_bytes_hinter(log, "d 0x%04X 2" % (CFGTAB + 16))[:2]) == soll, cpa.schirm(log)
    with open(os.path.join(arbeit_, "em0.bin"), "rb") as f:
        em = f.read()
    erwartet = kern[:0x8884] + SWAP_NEU + kern[0x888A:] if patch else kern
    assert em == erwartet, [hex(i) for i in range(len(em)) if em[i] != erwartet[i]][:10]


def test_lader_kennt_die_swapwerte():
    """The loader holds the old and the new swplo/nswap values once each (the compare and patch tables of CHKPAT)."""
    com = _com()
    assert com.count(SWAP_MUSTER) == 1 and com.count(SWAP_NEU) == 1


@gast
def test_original_typ2_swap_ab_352(tmp_path, monkeypatch):
    """K9.4: the original kernel, root = the delivered 8 x 512 root `DISK-ROOT` (type 2, 352 blocks): boots to the shell, the kernel
    reports swplo 351 (after startup) / nswap 256, every swap request of a load with swapping lies in 352..607."""
    # ps_pruefen=False: the /dev/swap of DISK-ROOT is rk0 (4,0), not the root unit, so `ps` cannot read the swapped user areas there
    _need()
    import shutil
    import gast_as
    from test_plus_cpa_k65 import _arbeit, _lauf65, _pruefe_zugriffe
    arbeit = _arbeit(tmp_path, "t2orig")
    wurzel = os.path.join(arbeit, "disk_root.hfe")
    shutil.copyfile(gast_as.disk("a5120_mutos8000_root_8x512.hfe"), wurzel)
    import cpa_lauf
    orig = cpa_lauf.skript

    def skript(*a, **k):                                # DISK-ROOT keeps mount/umount in /bin, not /etc
        t, nr = orig(*a, **k)
        return t.replace("/etc/mount", "/bin/mount").replace("/etc/umount", "/bin/umount"), nr
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    erg, anfragen, log, _ = _lauf65(arbeit, monkeypatch, "lauf", 2, wurzel=wurzel, wurzel_fmt="", last=4, ps_pruefen=False,
                                    com=_konfig((1, 1, 2, 1), (0xFF,) * 4), kernel=_kernel(arbeit))
    _pruefe_zugriffe(anfragen, 2)


# -------------------------------------------------------------------------- K9.5: boot message and uname

def test_uname_quelle():
    q = (pfade.pfad("userspace", "ergaenzung", "uname", "uname.c")).read_bytes()
    q.decode("ascii")
    assert b"/dev/kmem" in q and b"0x023EL" in q


@gast
def test_uname(tmp_path, monkeypatch):
    """Plus kernel over CP/A: the boot message line, `uname -a`, `uname` (without the capability) and the string in the kernel file
    agree; a wrong option gives the usage text (the program is the checked-in build of the guest compiler)."""
    _need()
    import cpa_lauf
    kern = _plus()
    kette = kern[KENN_ADR:KENN_ADR + 24].split(b"\0")[0].decode("ascii")
    assert re.fullmatch(r"MUTOS-PLUS [0-9.]+ [1-9]", kette), kette
    prog = pfade.pfad("userspace", "ergaenzung", "uname", "fertig", "uname.bin")
    orig = cpa_lauf.skript

    def skript(*a, **k):
        t, nr = orig(*a, **k)
        z = t.splitlines()
        z.insert(z.index("keys root\\r"), "screen")       # the boot screen before the login
        return "\n".join(z) + "\n", nr
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    arbeit = str(tmp_path)
    boot = cpa_disk.bootdiskette(arbeit, kernel=kern)
    info = {}
    erg = cpa_lauf.gast_befehle(os.path.join(arbeit, "u"), {"uname": prog.read_bytes()},
                                ["uname >/tmp/u1 2>&1", "uname -a >/tmp/u2 2>&1", "uname -x >/tmp/u3 2>&1"],
                                ["u1", "u2", "u3"], boot_hfe=boot, ausfuehrbar=["uname"], schirm=True, ausgabe=info)
    with open(info["log"], errors="replace") as f:
        log = f.read()
    boot_schirm = "\n".join(cpa.schirme(log)[0])
    zeilen = re.findall(r"^mem = \d+ (MUTOS-PLUS [0-9.]+ [1-9])\s*$", boot_schirm, re.M)      # "mem = 196608 MUTOS-PLUS 1.0 2"
    print("kernel file: %r, boot screen: %r, uname: %r, uname -a: %r" % (kette, zeilen, erg["u1"], erg["u2"]))
    assert zeilen == [kette], boot_schirm
    assert erg["u2"] == (kette + "\n").encode()
    assert erg["u1"] == (kette.rsplit(" ", 1)[0] + "\n").encode()
    assert erg["u3"].startswith(b"usage: uname")      # the exit status 2 is checked by tests/test_erg.py
