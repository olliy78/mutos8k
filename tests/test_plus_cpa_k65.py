"""Guard for plan 54a K6.5: root and swap on a type 3 disk (file system 1026 blocks, swap 414 blocks behind it).

Fast: tools/disks/bau_wurzel_wega.py builds the root disk (tree equal to the 26 x 128 root, s_fsize 1026).
Guest (`gast`), over CP/A:
 - the loader refuses a type 3 root for the original kernel and the K6.2c kernel (disks/gebaut/mutos_1216.plus-k62c or
   K1520_K62C_KERNEL), and for any file whose identification string (K9.3) has the capability digit 1 only; digit 2 or more is accepted;
 - with K1520_PLUS_KERNEL (a K6.5 kernel): type 3 typed into M8KCFG for unit 2, boot to the shell, work tests, ps/pstat,
   a load that swaps (every disk request is watched at the mailbox), the root file system stays intact; a second boot from
   the same disk; a type 1 root and a boot without the table keep swplo 250 / nswap 244.
K65_ARBEIT=<dir> keeps the work files below that directory.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT
from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import _kern
from test_plus_cpa_k66 import MELDUNG, _datei, STUECK
from test_plus_cpa_lader import (HDFRAGEN, WURZELFRAGE, KENN_ADR, LINIEN, UHRFRAGE, _block, _com_von, _kernel, _lauf, _need, _release_adr, cpa, kennung)

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import seg0karte  # noqa: E402
import emu  # noqa: E402  (tools)

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
import bau_wurzel_wega as wega  # noqa: E402
# plan 60 R5: the swap load and the swap checks live in tools/plus/swap_last.py (shared with tools/plus/kregress.py)
from swap_last import SWAP, SWV_C, swl_c, anfragen as _anfragen, pruefe_zugriffe as _pruefe_zugriffe  # noqa: E402,F401

gast = pytest.mark.gast
WURZEL1 = ((1, 1, 3, 1), (0xFF,) * 4)


def _arbeit(tmp_path, name):
    d = os.path.join(os.environ["K65_ARBEIT"], name) if os.environ.get("K65_ARBEIT") else str(tmp_path)
    os.makedirs(d, exist_ok=True)
    return d


def _wurzel(arbeit, name="wurzel.img"):
    if emu.fehlt():
        pytest.skip("emulator project not found")
    quelle = emu.mutos_disk(wega.QUELLE)
    if not os.path.isfile(quelle):
        pytest.skip("root disk of the emulator project missing")
    return wega.bauen(quelle, os.path.join(arbeit, name))


# ------------------------------------------------------------------------------------------ fast

def test_wurzeldiskette(tmp_path):
    """The builder compares the whole tree itself; here: size, super block, an independent check of the file system."""
    img = _wurzel(str(tmp_path))
    assert os.path.getsize(img) == 1440 * 512
    assert wega.superblock(img)[1] == 1026
    assert "ohne Befund" in wega.disktool("check", img, "--full")


# -------------------------------------------------------------------------- loader: marker

def _k62c():
    datei = os.environ.get("K1520_K62C_KERNEL") or str(pfade.pfad("disks", "gebaut", "mutos_1216.plus-k62c"))
    if not os.path.isfile(datei):
        pytest.skip("K6.2c kernel not there")
    with open(datei, "rb") as f:
        return f.read()


@gast
@pytest.mark.parametrize("welcher", ["original", "k62c"])
def test_alter_kernel_abgelehnt(tmp_path, welcher):
    """Format 1 root with a kernel that keeps the swap at block 250: message, A>, the U8001 is never released."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit) if welcher == "original" else _k62c()
    assert kern[KENN_ADR:KENN_ADR + 11] != b"MUTOS-PLUS "      # neither kernel has the identification string (the k62c one: old marker M8KCFG1 only)
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(*WURZEL1), "MUTOS.SYS": kern},
                ["emlog %s/em.log" % arbeit, "b 0x9000", "b 0x%04X" % _release_adr(), "keys M8KBOOT\\r",
                 'gscreen "THIS FORMAT" 600000000', "g 60000000", "screen", "emlog off"])
    t = cpa.schirm(log)
    assert MELDUNG in t and re.search(r"A>\.?$", t.rstrip()), t
    assert not re.search(r"\*\* bp", log), "neither the image nor the release of the U8001 may be reached"
    with open(os.path.join(arbeit, "em.log")) as f:
        assert "OUT PIO B-Daten=2C" not in f.read()


@gast
@pytest.mark.parametrize("marken,angenommen", [(kennung(2), True), (kennung(3), True), (kennung(1), False),
                                               (b"M8KCFG1\0M8KCFG2\0", False)], ids=["kap2", "kap3", "kap1", "alte_marken"])
def test_marke_fuer_die_wurzel(tmp_path, marken, angenommen):
    _need()
    arbeit = str(tmp_path)
    kern = _datei(marken, KENN_ADR if marken[:5] == b"MUTOS" else STUECK - 17)
    halt = _release_adr()
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(*WURZEL1), "MUTOS.SYS": kern},
                ["b 0x%04X" % halt, "keys M8KBOOT\\sK\\r", "g 100000000", "screen"])
    erreicht = re.search(r"bp.*PC=%04X" % halt, log, re.I) is not None
    assert erreicht == angenommen, cpa.schirm(log)
    assert angenommen or MELDUNG in cpa.schirm(log)


# -------------------------------------------------------------------------- guest with a K6.5 kernel

def _lauf65(arbeit, monkeypatch, name, fmt, wurzel=None, com=None, last=8, tests=(), extra=(), rueck=(), loeschen=False,
            tippen=(), kernel=None, wurzel_fmt="ds80_9x512", ps_pruefen=True):
    """Boot over CP/A (root = `wurzel` on C: or the 26 x 128 root), run `tests`, the load with `last` children (0 = none)
    and the commands `extra`.  kernel: kernel file (default K1520_PLUS_KERNEL), wurzel_fmt: mount format of `wurzel` ("" = by the
    image file), ps_pruefen: judge the ps output (False: root disks whose /dev/swap is not unit 2).  -> (outputs, disk requests, log, boot disk)."""
    import gastbau
    dir_ = os.path.join(arbeit, name)
    os.makedirs(dir_, exist_ok=True)
    null = os.path.join(dir_, "null4.bin")
    with open(null, "wb") as f:
        f.write(bytes(4))
    orig_vorspann, orig_skript = cpa_lauf.vorspann, cpa_lauf.skript

    def vorspann(a):
        z = orig_vorspann(a)
        i = z.index("keys M8KBOOT\\r")
        z[i:i] = list(tippen)
        if wurzel:
            k = z.index("mount C %s/root.hfe" % a)
            z[k] = ("mount C %s %s" % (wurzel, wurzel_fmt)).strip()
        k = z.index("keys r")
        vor = [seg0karte.wpa_postfach(kernel or _kern())]      # the original kernel has the mailbox at D532
        if loeschen:        # the loader has written the table, the U8001 is still in reset
            vor += ["load %s em:EB80" % null, "d em:EB80 8"]
        z[k:k] = vor
        return z

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    quellen = gastbau.testdateien(dir_)
    quellen.update(gastbau._cmd_programme(dir_, ("cmp",)))
    quellen["swl.c"] = swl_c(os.environ.get("MUTOS_EM"))
    quellen["swv.c"] = SWV_C
    befehle = [b for _, b in tests]
    befehle += ["cc -o /tmp/swv swv.c >/tmp/cc1.log 2>&1", "/tmp/swv >/tmp/swv.out"]
    namen = [n for n, _ in tests] + ["cc1.log", "swv.out"]
    if last:
        befehle += ["cc -o /tmp/swl swl.c >/tmp/cc2.log 2>&1", "/tmp/swl %d >/tmp/swl.log 2>&1" % last,
                    "(cat prf.c | cat | cat | cat | cat >/tmp/pip && cmp prf.c /tmp/pip && ls -l /tmp/pip) >/tmp/pipok 2>&1"]
        namen += ["cc2.log", "swl.log", "psl", "pstl", "pipok"]
    befehle += list(extra)
    namen += list(rueck)
    boot = cpa_disk.bootdiskette(dir_, kernel=kernel or _kern(), com=com)
    info = {}
    erg = cpa_lauf.gast_befehle(os.path.join(dir_, "boot"), quellen, befehle, namen, boot_hfe=boot, schirm=True,
                                ausfuehrbar=["ps", "pstat", "cmp"], frist=6_000_000_000, wanduhr=2400, ausgabe=info)
    monkeypatch.setattr(cpa_lauf, "vorspann", orig_vorspann)
    monkeypatch.setattr(cpa_lauf, "skript", orig_skript)
    with open(info["log"], errors="replace") as f:
        log = f.read()
    print("%s: run %.0f s, log %s" % (name, info["dauer"], info["log"]))
    assert "panic" not in log, re.findall(r".*panic.*", log)[:5]
    assert erg["swv.out"], ("no output of swv", erg["cc1.log"])
    ab, zahl = SWAP[fmt]
    assert erg["swv.out"].decode().strip() == "swplo=%d nswap=%d" % (ab - 1, zahl), erg["swv.out"]
    print(erg["swv.out"].decode().strip())
    if last:
        print(erg["swl.log"], erg["cc2.log"])
        print((erg["psl"] or b"").decode("latin-1"))
        print((erg["pstl"] or b"").decode("latin-1"))
        assert erg["swl.log"] == b"children %d good %d bad 0\n" % (last, last), erg["swl.log"]
        assert erg["pipok"] and b"/tmp/pip" in erg["pipok"], erg["pipok"]
        if ps_pruefen:
            _pruefe_ps(erg, last, zahl)
    return erg, _anfragen(log), log, os.path.join(dir_, "boot", "boot4.hfe")


def _pruefe_ps(erg, last, nswap):
    """ps names the swapped children (it reads their user area from /dev/swap at p_addr + swplo); pstat -p shows swap
    addresses inside the map."""
    ps = (erg["psl"] or b"").decode("latin-1")
    ausgelagert = [z for z in ps.splitlines() if re.search(r"(slp|SLP|RUN) ", z) and "swl" in z]    # '*' behind the state = in core
    assert ausgelagert, ps
    assert all("/tmp/swl %d" % last in z for z in ausgelagert), ausgelagert
    assert re.search(r"\bps\b", ps), ps
    zeilen = [z.split() for z in (erg["pstl"] or b"").decode("latin-1").splitlines() if re.match(r"^[0-9A-F]{4} ", z, re.I)]
    assert len(zeilen) >= last + 3, erg["pstl"]


def _intakt(wurzel, vorher, ausgabe=("etc/utmp", "etc/mtab")):
    """check --full and every entry of the source tree still there with the same contents (except the files MUTOS writes)."""
    assert "ohne Befund" in wega.disktool("check", wurzel, "--full")
    assert wega.superblock(wurzel)[1] == 1026
    import tempfile
    with tempfile.TemporaryDirectory(dir=os.path.dirname(wurzel)) as tmp:
        ist = wega.baum(wurzel, os.path.join(tmp, "a"))
    for p, (felder, inhalt) in vorher.items():
        assert p in ist, p
        if p not in ausgabe:
            assert ist[p][1] == inhalt, p
            for k in ("art", "mode", "uid", "gid", "rdev"):
                assert ist[p][0].get(k) == felder.get(k), (p, k)
    return ist


def _tippen_m8kcfg():
    """M8KCFG dialog: everything kept, except type 3 for unit 2 (the root disk)."""
    z = ["keys M8KCFG\\r", 'gscreen "Kernel file name" 300000000', "g 3000000"]

    def schritt(antwort, warte):
        z.extend(["keys " + antwort + "\\r", 'gscreen "%s" 300000000' % warte, "g 6000000"])
    for w in ("Load drive", "Unit 0 drive", "Unit 1 drive", "Unit 2 drive", "Unit 3 drive", "Unit 0 type",
              "Unit 1 type", "Unit 2 type"):
        schritt("", w)
    schritt("3", "Unit 3 type")
    for w in HDFRAGEN + [WURZELFRAGE, "Autostart"]:      # plan 51: the hard disk units
        schritt("", w)
    z.append("screen")
    schritt("", LINIEN[0])
    for w in LINIEN[1:] + [UHRFRAGE, "Save? (Y/N)"]:
        schritt("", w)
    z += ["screen", "keys Y", 'gscreen "M8KCFG: SAVED" 300000000', "g 6000000"]
    return z


@gast
def test_wurzel_format1(tmp_path, monkeypatch):
    """(a) boot, work tests, ps/pstat, lp; (b) swap on blocks >= 1026 only; (c) second boot, root intact."""
    _need()
    _kern()
    import gastbau
    arbeit = _arbeit(tmp_path, "f1")
    wurzel = _wurzel(arbeit)
    vorher = wega.baum(wurzel, os.path.join(arbeit, "vorher"))
    with open(wurzel, "rb") as f:
        leer = f.read()
    erg, anfragen, log, boot = _lauf65(arbeit, monkeypatch, "lauf1", 3, wurzel=wurzel, tests=gastbau.TESTS,
                                       tippen=_tippen_m8kcfg(), extra=["cat prf.c >/marke"])
    alles = cpa._alles(log)
    for s in ("capability 2", "at most 1026 blocks", "Unit 2 drive  : *  type: 3"):
        assert s in alles, (s, alles)
    com = _com_von(os.path.join(arbeit, "lauf1"), boot)
    i = _block(com)
    assert list(com[i + 36:i + 40]) == [1, 1, 3, 1], com[i:i + 48].hex(" ")
    assert gastbau.auswerten(erg), "work tests failed"
    _, ende = _pruefe_zugriffe(anfragen, 3)
    assert ende > 1026 + 244, "the load did not use more than the old 244 swap blocks"
    ist = _intakt(wurzel, vorher)
    with open(gastbau.G.cpfad("prf"), "rb") as f:
        prf = f.read()
    assert ist["marke"][1] == prf
    with open(wurzel, "rb") as f:
        nachher = f.read()
    geaendert = [b for b in range(1026, 1440) if nachher[b * 512:(b + 1) * 512] != leer[b * 512:(b + 1) * 512]]
    print("swap blocks changed on the disk: %d (%d..%d)" % (len(geaendert), geaendert[0], geaendert[-1]))
    assert len(geaendert) > 100

    # (c) a new boot from the same disk
    erg, anfragen, _, _ = _lauf65(arbeit, monkeypatch, "lauf2", 3, wurzel=wurzel, com=_konfig(*WURZEL1), last=0,
                                  extra=["cat /marke >/tmp/marke", "(ls -l /; ls -l /dev /etc /bin) >/tmp/ls 2>&1"],
                                  rueck=["marke", "ls"])
    assert erg["marke"] == prf
    assert b"marke" in erg["ls"] and b"swap" in erg["ls"]
    assert not [r for r in anfragen if r[0] == 2 and r[5] >= 1440]
    _intakt(wurzel, vorher)


@gast
@pytest.mark.parametrize("tabelle", ["format0", "ohne"])
def test_wurzel_format0(tmp_path, monkeypatch, tabelle):
    """(d) 26 x 128 root, with the table of the loader and with the table cleared: swplo 250 / nswap 244 as before."""
    _need()
    _kern()
    import gastbau
    arbeit = _arbeit(tmp_path, "f0_" + tabelle)
    erg, anfragen, log, _ = _lauf65(arbeit, monkeypatch, "lauf", 1, last=4, tests=gastbau.TESTS,
                                    loeschen=tabelle == "ohne")
    if tabelle == "ohne":
        assert re.search(r"EB80:?\s+00 00 00 00 01 08", log), "table signature not cleared"
    assert gastbau.auswerten(erg), "work tests failed"
    _pruefe_zugriffe(anfragen, 1)
    root = os.path.join(arbeit, "lauf", "boot", "root.hfe")
    assert "ohne Befund" in wega.disktool("check", root, "--full")
