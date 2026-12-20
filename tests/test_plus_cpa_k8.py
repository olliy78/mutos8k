"""Guard for plan 54b K8: no kernel start without a root disk that leaves room for the swap area.

mutoscpa (WURZEL_PRUEFEN) reads the super block of unit 2 before it releases the U8001; the mutos-plus kernel checks again
in iinit (-DPLUSCFG) and panics before anything is written.

Guest (`gast`), over CP/A, every run with its own wall-clock limit:
 - the check itself with super blocks patched into the Z80 buffer (boundaries of every rule);
 - real disks, one after the other in the root drive (empty, no file system, CP/A disk, 251 blocks, wrong layout), then the
   right one: reason on the screen, U8001 in reset, image unchanged, boot to login:;
 - type 3 (with K1520_PLUS_KERNEL): 1027 blocks and a type 1 disk refused, the 1026 block root boots; type 2 likewise (352 blocks);
 - autostart: notice without a key; with the boot disk in the root drive the request to change it;
 - kernel (K1520_PLUS_KERNEL), mutoscpa built WITHOUT its check: s_fsize = swplo boots, swplo + 1 panics, no disk write.
K8_ARBEIT=<dir> keeps the work files below that directory.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import shutil
import struct

import pytest

from conftest import PROJECT_ROOT
from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import _kern
from test_plus_cpa_k65 import _anfragen, _wurzel, wega
from test_plus_cpa_lader import _need, cpa

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import gast_as  # noqa: E402  (tools/kernel)
import seg0karte  # noqa: E402

gast = pytest.mark.gast
SRC = pfade.pfad("mutos_io", "cpa", "src", "mutoscpa.mac")
AUFRUF = "\tCALL WURZEL_PRUEFEN"
LESEN = "root disk: cannot be read"
KEIN = "root disk: no file system"
SWAPB = "root disk: file system reaches into the swap area"
WECHSEL = "Insert the MUTOS root disk in drive %s:, then press a key."
HINWEIS = ("Do not remove the root disk while MUTOS runs:", "swapping would destroy the file system of another disk.")
BUF_DISK = 0xA8B6
PANIK = "panic: root fs reaches into swap"


def _arbeit(tmp_path, name):
    d = os.path.join(os.environ["K8_ARBEIT"], name) if os.environ.get("K8_ARBEIT") else str(tmp_path)
    os.makedirs(d, exist_ok=True)
    return d


def _adressen(quelle=None):
    """-> {marks of mutoscpa, 'GELESEN': behind CALL PLATTE of the check, 'WARTET': CALL KBD_FLUSH after a refusal}."""
    b = cpa_disk._build()
    m = b.marken(quelle)
    img = b.abbild(quelle)
    ruf = bytes([0xCD]) + m["PLATTE"].to_bytes(2, "little")
    m["GELESEN"] = 0x9000 + img.index(ruf, m["WP_NEU"] - 0x9000) + 3
    m["WARTET"] = m["WP_TASTE"] - 3
    assert img[m["WARTET"] - 0x9000:m["WP_TASTE"] - 0x9000] == bytes([0xCD]) + m["KBD_FLUSH"].to_bytes(2, "little")
    return m


def _neu(arbeit, name, fs="mutos8k_26x128_mfm", blocks=250):
    """An empty file system of `blocks` blocks (s_fsize)."""
    p = os.path.join(arbeit, name)
    if os.path.exists(p):
        os.remove(p)
    wega.disktool("create", p, "--fs", fs, "--blocks", blocks)
    return p


def _kopie(arbeit, name, quelle):
    p = os.path.join(arbeit, name)
    shutil.copyfile(quelle, p)
    return p


def _roh(pfad):
    with open(pfad, "rb") as f:
        return f.read()


def _platten(arbeit):
    """-> (empty /tmp, /usr, original root, empty /mnt): copies in `arbeit`."""
    tmp = _neu(arbeit, "tmp.hfe", blocks=494)
    d0 = _neu(arbeit, "d0.hfe", blocks=494)
    usr = _kopie(arbeit, "usr.hfe", gast_as.disk(gast_as.PLATTEN["usr.hfe"]))
    root = _kopie(arbeit, "root.hfe", gast_as.disk(gast_as.PLATTEN["root.hfe"]))
    return tmp, usr, root, d0


def _lege(lw, bild):
    """Debugger lines that change the disk in drive `lw` (None = empty drive; .img files are raw type 3 images)."""
    z = ["eject " + lw]
    if bild:
        z.append("mount %s %s%s" % (lw, bild, " ds80_9x512" if bild.endswith(".img") else ""))
    return z


def _lauf(arbeit, zeilen, com=None, kernel=None, io_quelle=None, rw=False, frist=900, name="k8"):
    boot = cpa_disk.bootdiskette(arbeit, kernel=kernel, com=com, io_quelle=io_quelle)
    b, c, d = (cpa.diskette(arbeit, n + "0.hfe", cpa.GIDE_SYS) for n in "bcd")
    return cpa.lauf_dbg(arbeit, zeilen, boot, b, c, d, laufwerke=cpa_disk.LAUFWERKE, rw=rw, frist=frist, name=name)


def _treffer(log):
    """Addresses of the breakpoint hits in order."""
    return [int(a, 16) for a in re.findall(r"^\*\* bp[^\n]*?PC=([0-9A-F]{4})", log, re.M)]


def _grund(bild):
    z = [ln.strip() for ln in bild if "root disk:" in ln]
    return z[-1] if z else None


# ------------------------------------------------------------------------------------------ fast

def test_quelle():
    q = SRC.read_text(encoding="ascii")
    assert q.count(AUFRUF) == 1 and q.index("CALL MASKE\n") < q.index(AUFRUF) < q.index("CALL INIT\n")
    for n, v in ((1, 250), (2, 352), (3, 1026)):         # plan 54c: fixed limit per disk type
        assert re.search(r"^SWPLO%d\s+EQU\s+%d$" % (n, v), q, re.M), (n, v)
    for t in HINWEIS:
        assert t in q and len(t) <= 80
    conf = (pfade.pfad("kernel", "conf", "conf.c")).read_text(errors="replace")
    assert re.search(r"swplo\s*=\s*250", conf), "limit of type 1 = swplo of conf.c"


# ------------------------------------------------------------------------------ the rules, one by one

def _sb(isize, fsize, nfree):
    return struct.pack(">HIH", isize, fsize, nfree)


REGELN = [("nfree 51", _sb(15, 250, 51), KEIN), ("nfree 256", _sb(15, 250, 256), KEIN),
          ("isize 0", _sb(0, 250, 50), KEIN), ("isize 1", _sb(1, 250, 50), KEIN),
          ("isize = fsize", _sb(250, 250, 50), KEIN), ("isize > fsize", _sb(300, 250, 50), KEIN),
          ("isize E5E5", _sb(0xE5E5, 250, 50), KEIN), ("fsize 0", _sb(15, 0, 50), KEIN),
          ("fsize 251", _sb(15, 251, 50), SWAPB), ("fsize 506", _sb(15, 506, 50), SWAPB),
          ("fsize 65536", _sb(15, 0x10000, 50), SWAPB), ("fsize 010000FAH", _sb(15, 0x010000FA, 0), SWAPB),
          ("limit: 2, 250, 50", _sb(2, 250, 50), None)]


@gast
def test_regeln(tmp_path):
    """Original root in C:; the super block in the buffer is replaced after every read."""
    _need()
    arbeit = _arbeit(tmp_path, "regeln")
    m = _adressen()
    tmp, usr, root, d0 = _platten(arbeit)
    z = ["keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
    z += _lege("A", tmp) + _lege("B", usr) + _lege("C", root) + _lege("D", d0)
    z += ["b 0x%04X" % m[k] for k in ("GELESEN", "WARTET", "INIT")]
    z += ["keys r", "g 100000000"]
    for k, (_, sb, grund) in enumerate(REGELN):
        datei = os.path.join(arbeit, "sb%d.bin" % k)
        with open(datei, "wb") as f:
            f.write(sb)
        z += ["load %s 0x%04X" % (datei, BUF_DISK), "g 100000000", "screen"]
        if grund:
            z += ["g 1000000", "keys x", "g 100000000"]
    log = _lauf(arbeit, z)
    soll = []
    for _, _, grund in REGELN:
        soll += [m["GELESEN"], m["WARTET"] if grund else m["INIT"]]
    assert _treffer(log) == soll, [hex(a) for a in _treffer(log)]
    for (name, _, grund), bild in zip(REGELN, cpa.schirme(log)):
        if grund:
            assert _grund(bild) == grund, (name, bild)
    ende = "\n".join(cpa.schirme(log)[-1])
    assert all(t in ende for t in HINWEIS), ende


# --------------------------------------------------------------------------------------- real disks

def _folge(arbeit, m, faelle, gut, vor, com=None, kernel=None):
    """faelle = [(name, image or None, reason)] in the root drive one after the other, then `gut`.  Images are mounted
    writable and must stay unchanged.  -> log."""
    vorher = {b: _roh(b) for _, b, _ in faelle if b}
    z = ["emlog %s/em.log" % arbeit] + vor(faelle[0][1]) + ["b 0x%04X" % m["WARTET"], "b 0x%04X" % m["INIT"], "keys r",
                                                           "g 200000000"]
    for k in range(len(faelle)):
        bild = faelle[k + 1][1] if k + 1 < len(faelle) else gut
        z += ["screen", "g 1000000"] + _lege("C", bild) + ["keys x", "g 200000000"]
    z += ["screen", "emlog off", 'gscreen "login:" 600000000', "g 3000000", "screen"]
    log = _lauf(arbeit, z, com=com, kernel=kernel, rw=True)
    assert _treffer(log) == [m["WARTET"]] * len(faelle) + [m["INIT"]], [hex(a) for a in _treffer(log)]
    bilder = cpa.schirme(log)
    for (name, _, grund), bild in zip(faelle, bilder):
        print(name, "->", _grund(bild))
        assert _grund(bild) == grund, (name, bild)
        assert any(WECHSEL % "C" in ln for ln in bild), (name, bild)
    with open(os.path.join(arbeit, "em.log")) as f:
        em = [ln.split() for ln in f.read().splitlines()]
    reset = [w[3] for w in em if w[2:3] == ["RESET16"]]
    assert reset and reset[-1] == "1", ("the U8001 stays in reset", reset)
    for b, d in vorher.items():
        assert _roh(b) == d, "refused disk changed: " + b
    t = "\n".join(bilder[-2])
    assert all(s in t for s in HINWEIS), t
    assert "login:" in "\n".join(bilder[-1]) and "panic" not in log
    return log


def _maske(tmp, usr, d0):
    def vor(erste):
        return (["keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000'] + _lege("A", tmp) + _lege("B", usr) + _lege("C", erste)
                + _lege("D", d0))
    return vor


@gast
def test_falsche_disketten(tmp_path):
    """Type 1: empty drive, a UDOS disk (no file system), a CP/A disk, 251 blocks, a type 3 root,
    the delivered 8 x 512 root (352 blocks: type 1 refuses the layout); then the original."""
    _need()
    arbeit = _arbeit(tmp_path, "falsch0")
    m = _adressen()
    tmp, usr, root, d0 = _platten(arbeit)
    faelle = [("empty drive", None, LESEN),
              ("UDOS disk", _kopie(arbeit, "udos.hfe", gast_as.disk(gast_as.PLATTEN["boot.hfe"])), KEIN),
              ("CP/A disk", cpa.diskette(arbeit, "cpa.hfe", cpa.GIDE_SYS), LESEN),
              ("251 blocks", _neu(arbeit, "gross.hfe", blocks=251), SWAPB),
              ("type 3 root", _wurzel(arbeit, "wega.img"), LESEN),
              ("DISK-ROOT 8x512, 352 blocks", _kopie(arbeit, "disk.hfe", gast_as.disk("a5120_mutos8000_root_8x512.hfe")),
               LESEN)]
    _folge(arbeit, m, faelle, root, _maske(tmp, usr, d0))


@gast
@pytest.mark.parametrize("welcher", ["plus", "original"])
def test_falsche_disketten_typ2(tmp_path, welcher):
    """Type 2 on unit 2 (plus: K1520_PLUS_KERNEL; original: M8KBOOT patches swplo/nswap to 352/256, plan 54c K9.4): a 26 x 128 root,
    a type 3 root and 353 blocks are refused, the delivered 8 x 512 root (352 blocks) boots."""
    _need()
    kern = _kern() if welcher == "plus" else None
    arbeit = _arbeit(tmp_path, "falsch2" + welcher)
    m = _adressen()
    tmp, usr, root, d0 = _platten(arbeit)
    gut = _kopie(arbeit, "disk.hfe", gast_as.disk("a5120_mutos8000_root_8x512.hfe"))
    faelle = [("26x128 root", root, LESEN),
              ("type 3 root", _wurzel(arbeit, "wega.img"), LESEN),
              ("353 blocks", _neu(arbeit, "gross2.hfe", "mutos8k_ss77_8x512", 353), SWAPB)]
    com = _konfig((1, 1, 2, 1), (0xFF,) * 4)
    _folge(arbeit, m, faelle, gut, _maske(tmp, usr, d0), com=com, kernel=kern)


@gast
def test_falsche_disketten_typ3(tmp_path):
    """Type 3 on unit 2: 1027 blocks and a type 1 root are refused, the 1026 block root boots."""
    _need()
    kern = _kern()
    arbeit = _arbeit(tmp_path, "falsch1")
    m = _adressen()
    tmp, usr, root, d0 = _platten(arbeit)
    gut = _wurzel(arbeit, "wega.img")
    faelle = [("1027 blocks", _neu(arbeit, "gross.img", "wega_ds80_9x512", 1027), SWAPB),
              ("type 1 root", root, LESEN)]
    com = _konfig((1, 1, 3, 1), (0xFF,) * 4)
    _folge(arbeit, m, faelle, gut, _maske(tmp, usr, d0), com=com, kernel=kern)


def _auto(units):
    def a(b):
        from test_plus_cpa_lader import _neu_summe
        b[31:35] = bytes(units)
        b[35] = 1
        _neu_summe(b)
    from test_plus_cpa_lader import _com, _mit_block
    return _mit_block(_com(), a)


@gast
def test_autostart(tmp_path):
    """Autostart with the right root: the notice, then login:, no key."""
    _need()
    arbeit = _arbeit(tmp_path, "auto")
    m = _adressen()
    tmp, usr, root, d0 = _platten(arbeit)
    z = _lege("B", usr) + _lege("C", root) + _lege("D", d0)
    z += ["b 0x%04X" % m["WARTET"], "b 0x%04X" % m["INIT"], "keys M8KBOOT\\r", "g 200000000", "screen",
          'gscreen "login:" 600000000', "g 3000000", "screen"]
    log = _lauf(arbeit, z, com=_auto((0xFF,) * 4))
    assert _treffer(log) == [m["INIT"]]
    vorher, ende = ("\n".join(b) for b in cpa.schirme(log))
    assert all(t in vorher for t in HINWEIS), vorher
    assert "login:" in ende and "ready (r)" not in vorher + ende and "press a key" not in vorher


@gast
def test_autostart_bootdiskette_in_der_wurzel(tmp_path):
    """Unit 2 on A:, where the CP/A boot disk lies: request, change, boot."""
    _need()
    arbeit = _arbeit(tmp_path, "autoboot")
    m = _adressen()
    tmp, usr, root, d0 = _platten(arbeit)
    z = _lege("B", tmp) + _lege("C", usr) + _lege("D", d0)
    z += ["b 0x%04X" % m["WARTET"], "b 0x%04X" % m["INIT"], "keys M8KBOOT\\r", "g 200000000", "screen", "g 1000000"]
    z += _lege("A", root) + ["keys x", "g 200000000", "screen", 'gscreen "login:" 600000000', "g 3000000", "screen"]
    log = _lauf(arbeit, z, com=_auto((0xFF, 0xFF, 0, 0xFF)))
    assert _treffer(log) == [m["WARTET"], m["INIT"]], [hex(a) for a in _treffer(log)]
    erst, dann, ende = cpa.schirme(log)
    assert _grund(erst) == LESEN and any(WECHSEL % "A" in ln for ln in erst), erst
    assert all(t in "\n".join(dann) for t in HINWEIS)
    assert "login:" in "\n".join(ende) and "ready (r)" not in "\n".join(erst + dann + ende)


# --------------------------------------------------------------------------- second line: the kernel

def _ohne_pruefung(arbeit):
    """mutoscpa without the call of the check (stands for a start without it, e.g. over UDOS or with another loader)."""
    q = SRC.read_text(encoding="ascii")
    p = os.path.join(arbeit, "mutoscpa.mac")
    with open(p, "w", encoding="ascii") as f:
        f.write(re.sub(r"^\tCALL WURZEL_PRUEFEN.*\n", "", q, flags=re.M))
    return p


@gast
@pytest.mark.parametrize("fmt,blocks", [(1, 250), (1, 251), (2, 352), (2, 353), (3, 1026), (3, 1027)])
def test_kernel_grenze(tmp_path, fmt, blocks):
    """s_fsize = swplo boots; swplo + 1: panic in iinit, no write request, the image stays byte for byte."""
    _need()
    kern = _kern()
    arbeit = _arbeit(tmp_path, "kern%d_%d" % (fmt, blocks))
    quelle = _ohne_pruefung(arbeit)
    tmp, usr, root, d0 = _platten(arbeit)
    gross = blocks > {1: 250, 2: 352, 3: 1026}[fmt]
    if gross:
        wurzel = {1: lambda: _neu(arbeit, "gross.hfe", blocks=blocks),
                  2: lambda: _neu(arbeit, "gross.hfe", "mutos8k_ss77_8x512", blocks),
                  3: lambda: _neu(arbeit, "gross.img", "wega_ds80_9x512", blocks)}[fmt]()
    else:
        wurzel = {1: root, 2: _kopie(arbeit, "disk.hfe", gast_as.disk("a5120_mutos8000_root_8x512.hfe")),
                  3: None}[fmt] or _wurzel(arbeit, "wega.img")
    vorher = _roh(wurzel)
    z = _maske(tmp, usr, d0)(wurzel) + [seg0karte.wpa_postfach(kern), "keys r"]
    if gross:
        z += ['gscreen "panic:" 600000000', "g 100000000", "screen"]
    else:
        z += ['gscreen "login:" 600000000', "g 3000000", "screen"]
    com = _konfig((1, 1, fmt, 1), (0xFF,) * 4)
    log = _lauf(arbeit, z, com=com, kernel=kern, io_quelle=quelle, rw=True)
    t = cpa.schirm(log)
    anfragen = _anfragen(log)
    assert anfragen, "no disk request seen at the mailbox"
    schreiben = [r for r in anfragen if r[1] == 1]
    print("requests %d, writes %d, blocks %s" % (len(anfragen), len(schreiben), sorted({r[5] for r in anfragen})[:8]))
    if gross:
        assert PANIK in t, t
        assert not schreiben, schreiben
        assert [(r[0], r[5]) for r in anfragen] == [(2, 1)], anfragen
        assert _roh(wurzel) == vorher
    else:
        assert "login:" in t and "panic" not in log, t
