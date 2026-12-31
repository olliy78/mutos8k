"""Plan 61 T8: delivery of the two kernels.  MUTOS.SYS (EM256) and MUTOS1M.SYS (EM1024 with mapper) on one medium; the user
selects the file with M8KCFG ("Kernel file name"), there is no automatic choice and MUTOS.SYS stays the default.

  host    test_optionen          --kernel-em1024 needs a startable image / the floppy command
  guest   test_gast_diskette     4-floppy boot disk with both kernels: on em256 the disk as built starts the EM256 kernel;
                                 M8KCFG (in the guest) selects MUTOS1M.SYS and the EM1024 kernel starts on em1024+mapper; the
                                 changed disk halts on em256 with the message; M8KCFG selects MUTOS.SYS again
          test_gast_platte       the same from the GIDE hard disk without a floppy; ps, pstat and kstat of the image on both
                                 kernels (no floppy, cold start)
          test_gast_v7erg3       kstat and ps from the supplement disk v7erg3, mounted by the guest (at /usr: the MUTOS root
                                 disk has no mkdir), on both kernels
Guest tests need the emulator with the mapper (K1520EMU), the CP/M tool chain, $K1520_PLUS_KERNEL (EM256) and the EM1024
kernel ($K1520_PLUS_EM1024DIR/em1024, else built in the guest).
"""
import os
import re
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import bau_wurzel_platte as BAU  # noqa: E402
import cpa  # noqa: E402
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402
import hdrun  # noqa: E402
from test_plus_cpa_lader import _dialog, _need  # noqa: E402
from test_plus_em1024 import EM, MELDUNG, _kern  # noqa: E402
from test_plus_gide_wurzel import Lauf, ergebnis, sauber  # noqa: E402
from test_plus_gide_werkzeuge import FS  # noqa: E402

gast = pytest.mark.gast
MEM256 = r"(?m)^\s*\|?mem = 196608 MUTOS-PLUS \S+ \d\s*\|?\s*$"
# plan 71: all 226 pages behind the kernel text (13 pages from plus-m14 on, 12 before); the disk cache takes only free ones and is not set aside
MEM1024 = r"(?m)^\s*\|?mem = 925696 MUTOS-PLUS \S+ \d EM1024"
FRAGE = "any key cancels"


# ---------------------------------------------------------------------------------------------------------------- host

@pytest.mark.parametrize("args", [["--kernel-em1024", "x"], ["--kernel", "y", "--kernel-em1024", "x"]])
def test_optionen(args, capsys):
    with pytest.raises(SystemExit) as e:
        BAU.main(args)
    assert e.value.code == 2
    assert "--startfaehig" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        cpa_disk.main(["kstart", "--arbeit", "x", "--kernel-em1024", "y"])
    assert e.value.code == 2 and "only with diskette" in capsys.readouterr().err


def test_zweiter_kern_nur_startfaehig(tmp_path):
    with pytest.raises(BAU.Fehler, match="startable"):
        BAU.bauen(str(tmp_path / "x.img.gz"), None, kernel_em1024="x")


# ---------------------------------------------------------------------------------------------------------------- guest

def _kerne(tmp_path):
    k = os.environ.get("K1520_PLUS_KERNEL")
    if not k:
        pytest.skip("K1520_PLUS_KERNEL not set")
    return k, os.path.join(_kern(tmp_path, "em1024"), "mutos_1216")


def _get(hfe_or_img, name, ziel):
    subprocess.run([emu.binary("k1520disktool"), "get", hfe_or_img, name, "--to", str(ziel)], check=True, capture_output=True)


def _starten(tmp_path, monkeypatch, schritt, boot, em, waehle=None, halt=False):
    """One boot of the floppy `boot` (the run writes into its copy) on the board `em`.  waehle: kernel file name that M8KCFG
    enters before M8KBOOT.  halt: expect the halt message instead of the login.  -> (log, the boot disk after the run)."""
    arbeit = str(tmp_path / schritt)
    os.makedirs(arbeit)
    orig = cpa_lauf.vorspann

    def vorspann(a, quelle="d0"):
        z = orig(a, quelle)
        if not waehle:
            return z
        assert z[0].startswith('gscreen "A>"')
        return [z[0], "keys M8KCFG\\r", 'gscreen "Kernel file name" 300000000', "g 3000000"] + _dialog(waehle, "", "Y") + ["g 60000000"] + z[1:]

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    if halt:
        haken = os.path.join(arbeit, "haken.dbg")
        with open(haken, "w") as f:
            f.write('keys r\ngscreen "%s" 600000000\ng 100000000\nscreen\nq\n' % MELDUNG)
        monkeypatch.setenv("MUTOS_CPA_HOOK", haken)
    else:
        monkeypatch.delenv("MUTOS_CPA_HOOK", raising=False)
    aus = {}
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [{}], ["ls /etc/init >/tmp/ok"], ["ok"], boot_hfe=boot, ausgabe=aus, schirm=True,
                        em=em, haenger=True, frist=600_000_000)
    monkeypatch.setattr(cpa_lauf, "vorspann", orig)
    with open(aus["log"], errors="replace") as f:
        log = f.read()
    if waehle:
        assert "M8KCFG: SAVED" in log, log[-3000:]
    if halt:
        assert "screen matched" in log[log.rindex('gscreen "%s"' % MELDUNG):], log[-3000:]
        assert "login:" not in log[log.rindex("screen matched"):], log[-3000:]
    else:
        assert not aus["haenger"] and erg["ok"] == b"/etc/init\n", (aus["haenger"], log[-3000:])
    return log, os.path.join(arbeit, "boot", "boot4.hfe")


@gast
def test_gast_diskette(tmp_path, monkeypatch):
    _need()
    k256, k1024 = _kerne(tmp_path)
    disk = cpa_disk.bootdiskette(str(tmp_path / "disk"), kernel=k256, kernel_em1024=k1024)
    for name, datei in (("MUTOS.SYS", k256), ("MUTOS1M.SYS", k1024)):
        _get(disk, name, tmp_path / "get")
        with open(datei, "rb") as f:
            kern = f.read()
        gelesen = [p for p in (tmp_path / "get").rglob("*") if p.name.upper() == name]
        assert gelesen and gelesen[0].read_bytes()[:len(kern)] == kern, name
    log, _ = _starten(tmp_path, monkeypatch, "a_em256", disk, "em256")
    assert re.search(MEM256, log) and "EM1024" not in cpa.schirm(log), log[-3000:]
    log, neu = _starten(tmp_path, monkeypatch, "b_em1024", disk, EM, waehle="MUTOS1M.SYS")
    assert re.search(MEM1024, log), log[-3000:]
    _starten(tmp_path, monkeypatch, "c_falsch", neu, "em256", halt=True)
    log, _ = _starten(tmp_path, monkeypatch, "d_zurueck", neu, "em256", waehle="MUTOS.SYS")
    assert re.search(MEM256, log), log[-3000:]


def _schritte(praefix):
    """ps, pstat, kstat of the hard disk image; the results are /tmp/r/<praefix>..."""
    lf = Lauf()
    p = "/tmp/r/" + praefix
    lf.schritt("ps >%sps 2>&1" % p, "pstat -p >%spp 2>&1" % p, "/v7/bin/kstat >%sks 2>&1; echo $? >%skr" % (p, p))
    # the step scripts of both kernels live in one image
    lf.zeilen = [z.replace("/t/s", "/t/%ss" % praefix) for z in lf.zeilen]
    lf.dateien = {d.replace("t/", "t/" + praefix, 1) if d.startswith("t/") else d:
                  (v[0].replace(b"/t/m", b"/t/%sm" % praefix.encode()), v[1]) for d, v in lf.dateien.items()}
    return lf


@gast
def test_gast_platte(tmp_path):
    _need()
    k256, k1024 = _kerne(tmp_path)
    programme = os.environ.get("G5_PROGRAMME") or hdrun.programm_cache(str(tmp_path))
    zusatz = {}
    for n in ("a", "b"):
        zusatz.update(_schritte(n).dateien)
    bild = str(tmp_path / "start.img.gz")
    BAU.bauen(bild, programme, zusatz=zusatz, kernel=k256, kernel_em1024=k1024)
    for name in ("MUTOS.SYS", "MUTOS1M.SYS"):
        _get(bild, "lw0/" + name, tmp_path / "get")
    with open(k1024, "rb") as f:
        kern = f.read()
    assert (tmp_path / "get" / "lw0" / "MUTOS1M.SYS").read_bytes()[:len(kern)] == kern

    anmelden = ['gscreen "login:" 2400000000', "g 10000000", "screen", "keys root\\r", "g 200000000"]
    ende = ["keys sync\\r", "g 100000000", "keys sync\\r", "g 100000000", "g 60000000", "screen"]

    def kalt(name, zeilen, em):
        d = tmp_path / name
        d.mkdir()
        log, h = hdrun.emulate(str(d), zeilen, bild, None, 3600, em=em)          # no floppy at all
        assert not h, (h, cpa.schirm(log))
        return log

    # EM256: the image as built starts MUTOS.SYS
    log = kalt("a_em256", anmelden + _schritte("a").zeilen + ende, "em256")
    assert re.search(MEM256, log), cpa.schirm(log)
    fs = FS(bild, 1)
    assert re.search(r"\bsh\b", ergebnis(fs, "aps")) and "processes" in ergebnis(fs, "app"), ergebnis(fs, "aps")
    assert ergebnis(fs, "aks").strip() == "kstat: this kernel exports no counters" and ergebnis(fs, "akr") == "1\n"
    sauber(fs)

    # the user cancels the countdown, selects MUTOS1M.SYS in M8KCFG; the next cold start uses it
    z = ['gscreen "cancels: 5" 900000000', "g 1000000", "keys x", 'gscreen "cancelled" 100000000', "g 30000000",
         "keys M8KCFG\\r", 'gscreen "Kernel file name" 300000000', "g 3000000"] + _dialog("MUTOS1M.SYS", "", "Y") + ["g 60000000", "screen"]
    log = kalt("b_waehlen", z, EM)
    assert "M8KCFG: SAVED" in log, cpa.schirm(log)
    log = kalt("c_em1024", ['gscreen "%s" 900000000' % FRAGE] + anmelden + _schritte("b").zeilen + ende, EM)
    assert re.search(MEM1024, log), cpa.schirm(log)
    fs = FS(bild, 1)
    ps, ks = ergebnis(fs, "bps"), ergebnis(fs, "bks")
    assert re.search(r"\bsh\b", ps) and "processes" in ergebnis(fs, "bpp"), ps
    assert re.search(r"cache hits\s+\d+\s+\d+%", ks) and ergebnis(fs, "bkr") == "0\n", ks
    sauber(fs)

    # wrong pairing: the EM256 halts with the message
    log = kalt("d_falsch", ['gscreen "%s" 1800000000' % MELDUNG, "g 100000000", "screen"], "em256")
    assert MELDUNG in cpa.schirm(log) and "login:" not in cpa.schirm(log), cpa.schirm(log)
    os.remove(bild)


@gast
@pytest.mark.parametrize("fall", ["em256", "em1024"])
def test_gast_v7erg3(tmp_path, monkeypatch, fall):
    _need()
    k256, k1024 = _kerne(tmp_path)
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "disks" / "bau_v7erg.py"), "--nur", "3", "--ziel-ordner",
                        str(tmp_path / "v7")], capture_output=True, text=True, timeout=3600)
    assert r.returncode == 0, r.stdout + r.stderr
    scheibe = str(tmp_path / "v7" / "a5120_mutos8000_v7erg3_mfm.hfe")
    orig = cpa_lauf.vorspann

    def vorspann(a, quelle="d0"):
        z = orig(a, quelle)
        i = z.index("mount B %s/usr.hfe" % a)
        z[i] = "mount B %s/v7.hfe" % a
        return z

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    d = tmp_path / "boot"
    d.mkdir()
    shutil.copyfile(scheibe, d / "v7.hfe")
    platte = cpa_disk.bootdiskette(str(tmp_path / "disk"), kernel=k256 if fall == "em256" else k1024)
    aus = {}
    # the disk takes the place of the usr disk: the session mounts it at /usr.  No echo on the MUTOS root: kr exists when kstat failed
    befehle = ["/usr/bin/kstat >/tmp/ks 2>&1 || ls /etc/init >/tmp/kr", "/usr/bin/ps >/tmp/ps 2>&1"]
    erg = cpa_lauf.lauf(str(d), [{}], befehle, ["ks", "kr", "ps"], boot_hfe=platte, ausgabe=aus, schirm=True,
                        em=EM if fall == "em1024" else "em256", haenger=True, frist=1_000_000_000)
    t = {k: (v or b"").decode("latin-1") for k, v in erg.items()}
    assert not aus["haenger"], (aus["haenger"], t)
    assert re.search(r"\bsh\b", t["ps"]), t
    if fall == "em1024":
        assert t["kr"] == "" and re.search(r"cache hits\s+\d+\s+\d+%", t["ks"]), t
    else:
        assert t["kr"] == "/etc/init\n" and t["ks"].strip() == "kstat: this kernel exports no counters", t
