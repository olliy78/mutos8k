"""Plan 51 P6: the machine starts from the GIDE hard disk alone (lade ROM UL4, no floppy); CP/A runs `M8KBOOT WAIT`.

Guest (`gast`); needs K1520_PLUS_KERNEL (capability 4).  One image is built by tools/disks/bau_wurzel_platte.py --startfaehig;
every test works on a copy.  G5_PROGRAMME=<dir> as in test_plus_gide_wurzel.py.

  test_patchblock, test_konfiguration, test_optionen   host: what the option puts into the patch block / the start settings
  test_inhalt_e            E: holds the files, the other drives are those of the image of the emulator project
  test_kaltstart           no key at all -> countdown, login; multi user, /usr2, cc, sync; second cold start finds the file
  test_abbruch             a key during the countdown -> E>; no second countdown after warm starts; DIR, M8KCFG, M8KBOOT by hand;
                           the change of M8KCFG (autostart off: the operator mask) is used by the next cold start
  test_countdown           `M8KBOOT WAIT` takes 4..6 s; without WAIT (also K, WAITX, W) no countdown; `WAIT K`
  test_diskette_rk0        a floppy inserted after the start is mounted
  test_ohne_systemspuren   counter-test: without the system tracks of E: nothing starts
  test_diskette_in_a       a floppy without a system in A: at the cold start
"""
import gzip
import json
import os
import re
import shutil
import subprocess

import pytest

from conftest import PROJECT_ROOT
from test_plus_cpa_lader import _com, _dialog, _kernel, _lauf, cpa
from test_plus_gide_platte import _abbild, _lba
from test_plus_gide_wurzel import BAU, Lauf, ergebnis, programme, sauber, zyklen, HZ  # noqa: F401  (programme: fixture)
from test_plus_gide_werkzeuge import FS

import cpa_lauf  # noqa: E402  (tools/plus)
import hdrun  # noqa: E402
import emu  # noqa: E402

import start_platte  # noqa: E402  (tools/plus)

gast = pytest.mark.gast
SYSTEM = 'gscreen "TPA ist OK" 900000000'              # CP/A is up
FRAGE = "any key cancels"
INIT = 0x0200                                          # address of INIT in m8kboot.mac (behind the patch block)
MARKE = "hallo 42"
HALLO_C = 'main()\n{\n\tprintf("hallo %d\\n", 6 * 7);\n}\n'


# ------------------------------------------------------------------------------------------------------------------ host

def test_patchblock():
    com = _com()
    neu = BAU.start_com(com, "F", "G")
    i = com.find(b"M8KCFG")
    blk = neu[i:i + 128]
    assert neu[:i] == com[:i] and neu[i + 128:] == com[i + 128:]
    assert blk[35] == 1 and list(blk[31:35]) == [0xFF] * 4, "autostart; the floppy units keep their default"
    assert list(blk[52:61]) == [5, 6, 0, 0, 4, 4, 0, 0, 4]
    assert sum(blk) % 256 == 0
    with pytest.raises(BAU.Fehler):
        BAU.start_com(b"no block here", "F", "G")


def test_konfiguration(tmp_path):
    k = start_platte.konfiguration(str(tmp_path / "x.img.gz"))
    assert k["general"]["laderom"] == "ul4" and k["general"]["erweiterungsmodul"] == "em256"
    assert k["general"]["gide"]["basis"] == "D0" and k["general"]["gide"]["image"] == str(tmp_path / "x.img.gz")
    assert k["disks"] == [] and k["drive_types"] == ["K5601"] * 4


def test_konfiguration_em1024(tmp_path, monkeypatch):
    """plan 61: --em em1024+mapper sets the board and uses its own configuration file"""
    bild, gestartet = tmp_path / "x.img.gz", []
    bild.write_bytes(b"")
    (tmp_path / "run_a5120emu.sh").write_text("")
    monkeypatch.setattr(start_platte.emu, "repo", lambda: str(tmp_path))
    monkeypatch.setattr(start_platte.os, "execv", lambda prog, argv: gestartet.append(argv[-1]))
    for args, name, em in (([], "x.img.gz.yaml", "em256"), (["--em", "em1024+mapper"], "x.img.gz.em1024.yaml", "em1024+mapper")):
        start_platte.main([str(bild)] + args)
        assert gestartet[-1] == str(tmp_path / name)
        assert json.loads((tmp_path / name).read_text())["general"]["erweiterungsmodul"] == em


@pytest.mark.parametrize("args", [["--startfaehig"], ["--kernel", "x"]])
def test_optionen(args, capsys):
    with pytest.raises(SystemExit) as e:
        BAU.main(args)
    assert e.value.code == 2 and "--startfaehig" in capsys.readouterr().err


# ----------------------------------------------------------------------------------------------------------------- guest

@pytest.fixture(scope="module")
def bild_start(programme, tmp_path_factory):  # noqa: F811
    """The startable image, built once; the tests copy it."""
    kern = os.environ.get("K1520_PLUS_KERNEL")
    if not kern:
        pytest.skip("K1520_PLUS_KERNEL not set")
    zusatz = {"tmp/r/.keep": (b"", 0o666), "tmp/w/.keep": (b"", 0o666), "t/h.c": (HALLO_C.encode(), 0o644)}
    for schritte in (_schritte_arbeit, _schritte_wieder, _schritte_diskette):
        zusatz.update(schritte(Lauf()).dateien)
    ziel = str(tmp_path_factory.mktemp("startbild") / "start.img.gz")
    BAU.bauen(ziel, programme, zusatz=zusatz, kernel=kern)
    return ziel


def _umbenennen(lf, n):
    """The scripts of this step list are /t/<n>s<k> in the image (one image holds the scripts of all tests)."""
    lf.zeilen = [z.replace("/t/s", "/t/%ss" % n) for z in lf.zeilen]
    lf.dateien = {p.replace("t/", "t/" + n, 1) if p.startswith("t/") else p: (v[0].replace(b"/t/m", b"/t/%sm" % n.encode()), v[1])
                  for p, v in lf.dateien.items()}
    return lf


def _schritte_arbeit(lf):
    lf.mehrbenutzer()
    lf.schritt("cp /t/h.c h.c", "cc h.c >/tmp/r/cc 2>&1", "./a.out >/tmp/r/h", "cp h.c /usr2/h.c", "/etc/mount >/tmp/r/mt")
    return _umbenennen(lf, "a")


def _schritte_wieder(lf):
    lf.mehrbenutzer()
    lf.schritt("cat /usr2/h.c >/tmp/r/h2")
    return _umbenennen(lf, "w")


def _schritte_diskette(lf):
    lf.schritt("/etc/mount /dev/rk0 /mnt/rk0 >/tmp/r/mnt 2>&1", "cat /mnt/rk0/wer >/tmp/r/wer 2>&1",
               "/etc/umount /dev/rk0 >/tmp/r/um 2>&1")
    return _umbenennen(lf, "d")


def lauf(arbeit, bild, zeilen, scheiben=(), name="lauf", wanduhr=3600):
    """Cold start of the machine with the image `bild` (changed in place) and without floppies unless `scheiben` names them."""
    assert len(scheiben) <= 1
    text, h = hdrun.emulate(arbeit, zeilen, bild, scheiben[0] if scheiben else None, wanduhr, name)
    assert not h, (h, cpa.schirm(text))
    return text


def kopie(tmp_path, bild):
    z = str(tmp_path / "platte.img.gz")
    shutil.copyfile(bild, z)
    return z


ANMELDEN = ['gscreen "login:" 2400000000', "g 10000000", "screen", "keys root\\r", "g 200000000"]
ENDE = ["keys sync\\r", "g 100000000", "keys sync\\r", "g 100000000", "g 60000000", "screen"]


def keine_maske(log):
    for s in cpa.schirme(log):
        assert "ready (r)" not in "\n".join(s), "the operator mask was shown"


@gast
def test_inhalt_e(tmp_path, bild_start):
    ls = subprocess.run([emu.binary("k1520disktool"), "ls", bild_start, "lw0/*"], capture_output=True, text=True, check=True).stdout
    for n in ("@OS.COM", "M8KBOOT.COM", "M8KCFG.COM", "MUTOS.SYS", "SYSWRCPA.COM"):
        assert "lw0/" + n in ls, ls
    subprocess.run([emu.binary("k1520disktool"), "get", bild_start, "lw0/MUTOS.SYS", "--to", str(tmp_path)], check=True,
                   capture_output=True)
    kern = open(os.environ["K1520_PLUS_KERNEL"], "rb").read()
    assert (tmp_path / "lw0" / "MUTOS.SYS").read_bytes()[:len(kern)] == kern
    vorher, nachher = _abbild(cpa.GIDE_PLATTE), _abbild(bild_start)
    fremd = [s for s in range(len(vorher) // 512)
             if (s // 63) % 16 not in (0, 1, 2) and vorher[s * 512:s * 512 + 512] != nachher[s * 512:s * 512 + 512]]
    assert not fremd, "sectors of other drives changed: %s" % fremd[:10]


@gast
def test_kaltstart(tmp_path, bild_start):
    arbeit = str(tmp_path)
    bild = kopie(tmp_path, bild_start)
    z = ['gscreen "%s" 900000000' % FRAGE, "screen"] + ANMELDEN + _schritte_arbeit(Lauf()).zeilen + ENDE
    assert not any(x.startswith("keys") for x in z[:z.index("keys root\\r")])
    log = lauf(arbeit, bild, z)
    keine_maske(log)
    print("login: %.1f s (machine time from power on)" % (zyklen(log) / HZ))
    fs, usr2 = FS(bild, 1), FS(bild, 2)
    assert ergebnis(fs, "h") == MARKE + "\n", (ergebnis(fs, "cc"), ergebnis(fs, "h"))
    assert "/usr2" in ergebnis(fs, "mt"), ergebnis(fs, "mt")
    assert usr2.data(usr2.walk()["/h.c"]).decode() == HALLO_C
    sauber(fs)
    sauber(usr2)
    log = lauf(arbeit, bild, ANMELDEN + _schritte_wieder(Lauf()).zeilen + ENDE, name="wieder")
    fs = FS(bild, 1)
    assert ergebnis(fs, "h2") == HALLO_C
    sauber(fs)


def _bilder(log):
    return ["\n".join(s) for s in cpa.schirme(log)]


@gast
def test_abbruch(tmp_path, bild_start):
    arbeit = str(tmp_path)
    bild = kopie(tmp_path, bild_start)
    z = ['gscreen "cancels: 5" 900000000', "g 1000000", "keys x", 'gscreen "cancelled" 100000000', "g 30000000", "screen"]
    z += ["keys \\x03", "g 60000000", "screen"]                           # warm start: more than 5 s, no countdown again
    z += ["keys DIR\\r", 'gscreen "M8KCFG" 300000000', "g 30000000", "screen"]
    z += ["keys M8KCFG\\r", 'gscreen "Kernel file name" 300000000', "g 3000000"] + _dialog("", "", "Y", auto="N")
    z += ["g 60000000", "screen"]                                          # warm start after M8KCFG
    z += ["keys M8KBOOT\\r", 'gscreen "ready (r)" 900000000', "g 10000000", "screen", "keys r"] + ANMELDEN
    log = lauf(arbeit, bild, z)
    b = _bilder(log)
    abbruch = next(i for i, s in enumerate(b) if "cancelled" in s)
    assert "E>" in b[abbruch].split("cancelled")[1], b[abbruch]
    nach_warmstart = b[abbruch + 1]
    assert nach_warmstart.count(FRAGE) <= 1 and "login:" not in nach_warmstart, nach_warmstart
    assert any(re.search(r"MUTOS +SYS", s) for s in b), "DIR does not show MUTOS.SYS"
    assert "M8KCFG: SAVED" in log
    assert "login:" in cpa.schirm(log), cpa.schirm(log)
    log = lauf(arbeit, bild, ['gscreen "%s" 900000000' % FRAGE, 'gscreen "ready (r)" 900000000', "g 10000000", "screen"], name="wieder")
    assert "ready (r)" in cpa.schirm(log), cpa.schirm(log)


@gast
def test_countdown(tmp_path):
    """On a CP/A floppy with the original kernel, K mode (no root needed)."""
    arbeit = str(tmp_path)
    dateien = {"M8KBOOT.COM": _com(), "MUTOS.SYS": _kernel(arbeit)}
    z = ["keys M8KBOOT\\sWAIT\\sK\\r", 'gscreen "cancels: 5" 300000000', "b 0x%04X" % INIT, "g 60000000",
         'gscreen "U8001 STARTED" 300000000', "screen"]
    log = _lauf(arbeit, dateien, z, name="wartet")
    takte = int(re.search(r"\(dbg\) g 60000000\s+\(ran (\d+) cyc\)\s+\*\* bp ZVE1 @?.*PC=%04X" % INIT, log).group(1))
    print("from the first digit to INIT: %.2f s" % (takte / HZ))
    assert 4.0 <= takte / HZ <= 6.0
    assert "cancels: 5 4 3 2 1" in cpa.schirm(log) and "U8001 STARTED" in cpa.schirm(log), cpa.schirm(log)
    for n, arg in enumerate(("\\sK", "\\sWAITX\\sK", "\\sW\\sK", "\\sK\\sWAIT")):
        log = _lauf(arbeit, dateien, ["keys M8KBOOT%s\\r" % arg, 'gscreen "U8001 STARTED" 300000000', "screen"], name="ohne%d" % n)
        assert FRAGE not in cpa.schirm(log) and "U8001 STARTED" in cpa.schirm(log), (arg, cpa.schirm(log))


@gast
def test_diskette_rk0(tmp_path, bild_start):
    arbeit = str(tmp_path)
    bild = kopie(tmp_path, bild_start)
    img = _diskette(arbeit, "disk A\n")
    z = ANMELDEN + ["mount A %s" % img] + _schritte_diskette(Lauf()).zeilen + ENDE
    log = lauf(arbeit, bild, z)
    fs = FS(bild, 1)
    assert ergebnis(fs, "wer") == "disk A\n", (ergebnis(fs, "mnt"), ergebnis(fs, "wer"))
    assert not ergebnis(fs, "um").strip()
    sauber(fs)


def _diskette(arbeit, text):
    """A MUTOS data disk (a file system, no CP/A system) with the file `wer`."""
    img = os.path.join(arbeit, "fd.hfe")
    cpa_lauf.gastlauf._create(img, 40)
    with open(os.path.join(arbeit, "wer"), "w") as f:
        f.write(text)
    cpa_lauf.gastlauf._put(img, [os.path.join(arbeit, "wer")])
    return img


@gast
def test_ohne_systemspuren(tmp_path, bild_start):
    d = bytearray(gzip.open(bild_start, "rb").read())
    for s in range(63):                                    # cylinder 0 of head 0: boot header and start of the system tracks
        d[s * 512:(s + 1) * 512] = bytes(512)
    bild = str(tmp_path / "leer.img.gz")
    with gzip.open(bild, "wb", compresslevel=1) as f:
        f.write(d)
    log = lauf(str(tmp_path), bild, ["g 900000000", "screen"])
    s = cpa.schirm(log)
    print(s)
    assert "TPA" not in s and "login:" not in s and "E>" not in s


@gast
def test_diskette_in_a(tmp_path, bild_start):
    """The lade ROM tries the floppy first; a floppy without a system must not stop the start from the hard disk."""
    arbeit = str(tmp_path)
    bild = kopie(tmp_path, bild_start)
    log = lauf(arbeit, bild, ['gscreen "login:" 2400000000', "g 10000000", "screen"], scheiben=[_diskette(arbeit, "x\n")])
    print(cpa.schirm(log))
    assert "login:" in cpa.schirm(log)
