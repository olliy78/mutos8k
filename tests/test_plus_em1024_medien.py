"""Plan 68 M7b: the data carriers of the EM1024 supplements (m1erg1..3, hard disk --ergaenzungen) and the rule of plan 68
section 5.1: an E811 or E831 program is only on an m1erg disk or below /m1.

  host   the headers of every program of every plus data carrier described in the tree (checked-in builds, MUTOS archives,
         bauangaben, the hard disk contents as built in memory) and of the built images that are present; counter-check with
         a wrong file
  guest  (a) m1erg1 on the EM1024: vi writes a file, view, csh runs a script    (b) the same disk on the EM256: `too big`,
         the system goes on    (c) hack from m1erg2 with the hack directory m1erg3 shows a map    (e) the base programs of m1erg4
         installed as its LIESMICH says    (d) hard disk with the supplements: vi and hack from /m1/bin, csh, cc -O on the EM1024 kernel
Guest tests need the emulator with the mapper, $K1520_E831_KERNEL (EM1024), $K1520_PLUS_KERNEL (EM256, for b) and the
finished programs ($MUTOS_EM1024_BIN, default mutos-plus/arbeit/em1024).

Plan 71 B, the FM images (MF3200, 8"): test_gast_fm_* boot the 3-drive CP/A variant (plan 58, A: = 8" FM, B:, C: = K5601),
root on B:, /tmp or /usr on C:, the FM disk of the test in A: (/dev/rk1) -- m1erg1 (vi, view, csh), m1erg2 with m1erg3
(hack, the game directory is changed in the drive), m1erg4 (c2 and sh of the disk, cc -O).
"""
import glob
import gzip
import json
import os
import shutil
import struct
import subprocess
import sys
import zipfile

import pytest

from conftest import PROJECT_ROOT

for _p in ("tools/plus", "tools/disks", "tools/userspace", "tools"):
    sys.path.insert(0, str(PROJECT_ROOT / _p))
import bau_m1erg as M1  # noqa: E402
import bau_v7erg  # noqa: E402
import bau_wurzel_platte as BAU  # noqa: E402
import cpa  # noqa: E402
import emu  # noqa: E402
import pfade  # noqa: E402

gast = pytest.mark.gast
NUR_EM1024 = (b"\xe8\x11", b"\xe8\x31")


def verstoesse(traeger, dateien):
    """-> [path] of the E811/E831 files of `dateien` ({path: bytes}) that must not be on the data carrier `traeger`."""
    return ["%s:%s" % (traeger, p) for p, b in sorted(dateien.items())
            if b[:2] in NUR_EM1024 and not (traeger.startswith("m1erg") or p.lstrip("/").startswith("m1/")
                                             or "_m1erg" in traeger)]


def _lies(*p):
    with open(os.path.join(*p), "rb") as f:
        return f.read()


# ---------------------------------------------------------------------------------------------------------------- host

def test_gegenprobe():
    falsch = b"\xe8\x31" + bytes(46)
    assert verstoesse("v7erg1", {"bin/x": falsch}) == ["v7erg1:bin/x"]
    assert verstoesse("platte", {"bin/x": falsch, "m1/bin/vi": falsch, "usr/m1/x": b"\xe8\x11"}) == ["platte:bin/x", "platte:usr/m1/x"]
    assert verstoesse("m1erg1", {"bin/ex": falsch}) == []
    assert verstoesse("v7erg1", {"bin/x": b"\xe8\x07", "bin/y": b"\xe8\x10"}) == []


def test_eingecheckte_programme():
    """every checked-in plus build (userspace/*/fertig) goes to the base system"""
    wurzel = PROJECT_ROOT / "mutos-plus"
    # plan 71 E2: erg programs with "em1024": true are E811 and come only with the EM1024 supplements (below /m1)
    em1024 = {p.parent.name for p in wurzel.glob("userspace/ergaenzung/*/erg.json") if json.loads(p.read_text()).get("em1024")}
    d = {str(p.relative_to(wurzel)): p.read_bytes() for p in wurzel.glob("userspace/**/fertig/*.bin")
         if p.parent.parent.name not in em1024}
    assert len(d) > 20
    assert verstoesse("fertig", d) == []


def test_bauangaben_v7erg():
    import pipeline
    n = 0
    for nr in bau_v7erg.SCHEIBEN:
        a = bau_v7erg.bauangaben(nr)
        d = {"bin/" + p: _lies(str(pfade.ort("userspace", "ergaenzung", p, "fertig", p + ".bin"))) for p in a.get("bin", "").split()}
        d.update({"bin/" + p: pipeline.fertig_lesen(p) for p in a.get("userbin", "").split()})
        n += len(d)
        assert verstoesse("v7erg" + nr, d) == []
    assert n > 40


def test_e810_aus_den_quellen():
    """the checked-in E810 programs belong to the current sources (tools/plus/e810bau.py, then --ablegen)"""
    import hashlib

    import e810bau
    for p in e810bau.GELIEFERT:
        b = _lies(e810bau.FERTIG, p + ".bin")
        assert _lies(e810bau.FERTIG, p + ".quelle").decode().split() == [e810bau.schluessel(p, b""), hashlib.sha256(b).hexdigest(), "libc", e810bau.libc_summe()], p
        assert b[:2] == (b"\xe8\x07" if p in e810bau.FLACH else b"\xe8\x10"), p


def test_archive_mutos():
    """the disks the hard disk root and the floppy sets are made of"""
    n = 0
    for z in glob.glob(str(pfade.ort("disks", "original")) + "/*.zip"):
        with zipfile.ZipFile(z) as f:
            d = {i[len("dateien/"):]: f.read(i) for i in f.namelist() if i.startswith("dateien/") and not i.endswith("/")}
        n += len(d)
        assert verstoesse(os.path.basename(z), d) == []
    assert n > 50


def _atrappen(tmp_path):
    """EM1024 programs and sh that consist of a header only: the contents of the hard disk without a guest build"""
    d = tmp_path / "prog"
    for p, b in (("ex/ex.bin", b"\xe8\x31"), ("csh/csh.bin", b"\xe8\x31"), ("hack/hack.bin", b"\xe8\x31"),
                 ("hack/hack.strings", b"x\0")):
        (d / p).parent.mkdir(parents=True, exist_ok=True)
        (d / p).write_bytes(b + bytes(46))
    return str(d)


def test_platte_inhalt(tmp_path):
    fs = BAU.Dateisystem(BAU.FSIZE)
    try:
        BAU.fuellen(fs, {}, ausgabe=lambda *a: None)
    except FileNotFoundError as e:
        pytest.skip("MUTOS disks not built: %s" % e)
    d = _atrappen(tmp_path)
    vorher_sh = fs.inodes[fs.pfade["bin/sh"]]["mode"]
    BAU.ersetzen(fs, d)
    BAU.ergaenzen(fs, d)
    ino = lambda p: fs.inodes[fs.pfade[p]]
    assert ino("bin/sh")["mode"] == vorher_sh
    import e810bau
    for p in e810bau.GELIEFERT:                 # every delivered program is on the image, and nothing else is replaced
        assert ino(e810bau.ZIEL[p])["data"] == _lies(e810bau.FERTIG, p + ".bin"), p
    assert set(BAU.EM1024_ERSATZ) == {e810bau.ZIEL[p] for p in e810bau.GELIEFERT}
    assert fs.pfade["m1/bin/vi"] == fs.pfade["m1/bin/ex"] == fs.pfade["m1/bin/view"] == fs.pfade["m1/bin/edit"]
    for p in ("m1/bin/csh", "m1/bin/hack", "etc/termcap", "usr/games/lib/hackdir/strings", "usr/games/lib/hackdir/record",
              "usr/games/lib/hackdir/save", "m1/lib/ex.lizenz", "m1/lib/csh.lizenz", "m1/lib/hack.lizenz",
              "usr/games/lib/hackdir/hack.lizenz"):
        assert p in fs.pfade, p
    assert b"PATH=:/m1/bin:" in ino(".profile")["data"] and b"TERM=console" in ino(".profile")["data"]
    dateien = {p: ino(p)["data"] for p, n in fs.pfade.items() if fs.inodes[n]["mode"] & 0o170000 == 0o100000}
    assert dateien["m1/bin/ex"][:2] == b"\xe8\x31" and verstoesse("platte", dateien) == []
    dateien["bin/vi"] = dateien["m1/bin/ex"]
    assert verstoesse("platte", dateien) == ["platte:bin/vi"]


def test_scheiben_inhalt():
    """the real programs: E831, hack.strings belongs to the sources of hack, every disk fits"""
    try:
        teile = {n: M1.inhalt(n) for n in M1.SCHEIBEN}
    except M1.Fehler as e:
        pytest.skip(str(e))
    import json

    import ovbau
    q = PROJECT_ROOT / "mutos-plus" / "userspace" / "em1024" / "hack"
    assert M1.programm("hack/hack.strings") == ovbau.quellen("hack", json.loads((q / "ovbau.json").read_text()))[1]
    for n, t in teile.items():
        a = M1.bauangaben(n)
        bloecke = sum((len(b) + 511) // 512 + (len(b) > 5120) + (len(b) > 70656) for _, b, _ in t)
        frei = int(a["bloecke"]) - 2 - (int(a["inodes"]) + 7) // 8 - bloecke - 6
        assert frei > 0, (n, frei)
        assert verstoesse("m1erg" + n, {p: b for p, b, _ in t}) == []
    assert {p for p, b, _ in teile["1"] + teile["2"] if b[:2] == b"\xe8\x31"} == {"bin/ex", "bin/csh", "bin/hack"}
    assert {p for p, b, _ in teile["4"] if b[:2] == b"\xe8\x10"} == {"bin/" + p for p in ("sh", "ed", "vmake", "cc", "as")} | {
        "lib/" + p for p in ("cpp", "c0", "c1")}
    assert dict((p, b) for p, b, _ in teile["4"])["lib/c2"][:2] == b"\xe8\x07"
    for n, lizenz in (("1", "lib/ex.lizenz"), ("1", "lib/csh.lizenz"), ("2", "lib/hack.lizenz"), ("3", "hack.lizenz")):
        assert lizenz in [p for p, _, _ in teile[n]]
    assert b"Stichting Centrum" in dict((p, b) for p, b, _ in teile["2"])["lib/hack.lizenz"]


def test_fm_abbilder_sind_fm(tmp_path):
    """plan 71 B: the MF3200 images are recorded in FM (m1erg1 with its hard links was written back as MFM), MFM ones in MFM;
    the hard links are there"""
    if cpa.fehlt(True):
        pytest.skip("emulator or CP/M tool chain missing")
    import bau_aus_archiv
    n_gebaut = []
    for n in M1.SCHEIBEN:
        try:
            pfade_ = M1.bauen(n, str(tmp_path), ausgabe=lambda *a: None)
        except M1.Fehler:
            continue            # the E831 programs are not built (arbeit/em1024)
        fm, mfm = pfade_
        assert "fm_ss77_26x128" in bau_aus_archiv.disktool("info", fm), n
        assert "fm_ss77_26x128" not in bau_aus_archiv.disktool("info", mfm), n
        if n == "1":
            assert "bin/vi\n" in bau_aus_archiv.disktool("ls", fm)
        n_gebaut.append(n)
    if "1" not in n_gebaut:
        pytest.skip("needs the E831 programs of m1erg1 (tools/userspace/ovbau.py)")


def test_gebaute_abbilder(tmp_path):
    """every image present in the gebaut folders of both trees"""
    bilder = [p for d in ("mutos-plus/disks/gebaut", "mutos8000/disks/gebaut") for p in PROJECT_ROOT.glob(d + "/**/*")
              if p.name.endswith((".hfe", ".img.gz")) and "_boot_udos" not in p.name]
    if not bilder:
        pytest.skip("no built images")
    import hdfs
    for i, p in enumerate(sorted(bilder)):
        if p.name.endswith(".img.gz"):
            if not p.name.startswith("wurzel"):
                continue
            fs = hdfs.FS(str(p), 1)
            d = {k.lstrip("/"): fs.data(n) for k, n in fs.walk().items() if fs.inode(n)[0] & 0o170000 == 0o100000}
        else:
            if emu.fehlt():
                pytest.skip("emulator project not found (K1520EMU)")
            ziel = tmp_path / str(i)
            r = subprocess.run([emu.binary("k1520disktool"), "get", str(p), "*", "--to", str(ziel)], capture_output=True)
            if r.returncode:
                continue        # no file system the DiskTool knows (CP/A system disks)
            d = {str(f.relative_to(ziel)): f.read_bytes() for f in ziel.rglob("*") if f.is_file()}
        assert verstoesse(p.name.replace("a5120_mutos8000_", ""), d) == [], p


# ---------------------------------------------------------------------------------------------------------------- guest

WURZELPROMPT = "Vorab getippte"


def _braucht(kernel_var):
    k = os.environ.get(kernel_var)
    if not k:
        pytest.skip("%s not set" % kernel_var)
    if cpa.fehlt(True):
        pytest.skip("emulator or CP/M tool chain missing")
    try:
        M1.programm("ex/ex.bin")
    except M1.Fehler as e:
        pytest.skip(str(e))
    return k


def _scheibe(tmp_path, n):
    return M1.bauen(n, str(tmp_path / "scheiben"), laufwerke=("k5601",), ausgabe=lambda *a: None)[0]


def _schritte_zeilen(schritte):
    """[(keys, pattern)] -> debugger lines: type, wait for the pattern, let the program settle, print the screen"""
    z = []
    for tasten, muster in schritte:
        z += ["keys " + tasten.replace(" ", "\\s"), 'gscreen "%s" 3000000000' % muster, "g 100000000", "screen"]
    return z


def _sitzung(arbeit, kernel, em, scheiben, schritte, extra=None):
    """Boot from floppy (root in C:, empty /tmp in A:), `scheiben` {drive: image} in B: and D:, log in as root.
    extra: files on the /tmp disk.  -> (screens, one per step; folder with the files of /tmp after sync)."""
    import cpa_disk
    import cpa_lauf
    import gast_as
    import gastlauf
    import hdrun
    os.makedirs(arbeit)
    boot = cpa_disk.bootdiskette(arbeit, kernel=kernel)
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["root.hfe"]), os.path.join(arbeit, "root.hfe"))
    tmp = os.path.join(arbeit, "tmp.hfe")
    gastlauf._create(tmp, 100)
    q = os.path.join(arbeit, "qt")
    os.makedirs(q)
    for n, b in (extra or {"leer": b""}).items():
        with open(os.path.join(q, n), "wb") as f:
            f.write(b)
    gastlauf._put(tmp, [os.path.join(q, n) for n in sorted(os.listdir(q))])
    for lw, ziel in (("B", "usr"), ("D", "d0")):
        shutil.copyfile(scheiben.get(lw, tmp), os.path.join(arbeit, ziel + ".hfe"))
    bild = os.path.join(arbeit, "platte.img.gz")
    shutil.copyfile(cpa.GIDE_PLATTE, bild)
    zeilen = cpa_lauf.vorspann(arbeit) + ["keys root\\r", "g 100000000"] + _schritte_zeilen(schritte) + [
        "keys sync;sync\\r", "g 200000000"]
    log, haenger = hdrun.emulate(arbeit, zeilen, bild, boot, 3600, em=em)
    assert not haenger, (haenger, cpa.schirm(log))
    ziel = os.path.join(arbeit, "zurueck")
    subprocess.run([emu.binary("k1520disktool"), "get", tmp, "*", "--to", ziel], check=True, capture_output=True)
    os.remove(bild)
    return cpa.schirme(log)[-len(schritte):], ziel


def _text(schirm):
    return "\n".join(schirm)


@gast
def test_gast_m1erg1_em1024(tmp_path):
    kernel = _braucht("K1520_E831_KERNEL")
    skript = b"set a=(eins zwei drei)\n@ n = 6 * 7\necho $#a $a[2] n=$n >c.out\n"
    schritte = [
        ("/etc/mount /dev/rk1 /usr;/etc/mount /dev/rk0 /tmp;cd /tmp;cat /usr/etc/profile\\r", "export M1"),
        ("M1=/usr;. /usr/etc/profile;vi f.txt\\r", "New file"),
        ("ihallo aus vi\\e:wq\\r", "characters"),
        ("view f.txt\\r", "Read only"),
        (":q\\r", "# "),
        ("csh t.csh;cat c.out\\r", "n=42"),
    ]
    schirme, t = _sitzung(str(tmp_path / "a"), kernel, "em1024+mapper", {"B": _scheibe(tmp_path, "1")}, schritte,
                          {"t.csh": skript})
    assert _lies(t, "f.txt") == b"hallo aus vi\n", _text(schirme[2])
    assert _lies(t, "c.out") == b"3 zwei n=42\n", _text(schirme[5])


@gast
def test_gast_m1erg1_em256(tmp_path):
    kernel = _braucht("K1520_PLUS_KERNEL")
    schritte = [
        ("/etc/mount /dev/rk1 /usr;/etc/mount /dev/rk0 /tmp;cd /tmp;cat /usr/etc/profile\\r", "export M1"),
        ("M1=/usr;. /usr/etc/profile;vi f.txt\\r", "too big"),
        ("csh\\r", "csh: too big"),
        ("ls /etc/i*\\r", "/etc/init"),
    ]
    schirme, _ = _sitzung(str(tmp_path / "b"), kernel, "em256", {"B": _scheibe(tmp_path, "1")}, schritte)
    assert "vi: too big" in _text(schirme[1]) and "csh: too big" in _text(schirme[2]), _text(schirme[2])


@gast
def test_gast_m1erg2_hack(tmp_path):
    kernel = _braucht("K1520_E831_KERNEL")
    schritte = [
        ("/etc/mount /dev/rk1 /usr;/etc/mount /dev/rk3 /mnt;cat /usr/etc/profile\\r", "export M1"),
        ("M1=/usr;. /usr/etc/profile;hack\\r", "experienced"),
        ("y", "what kind of character"),
        ("t", "welcome to hack"),
        (" Qy Qy Qy", "points"),
    ]
    schirme, _ = _sitzung(str(tmp_path / "c"), kernel, "em1024+mapper",
                          {"B": _scheibe(tmp_path, "2"), "D": _scheibe(tmp_path, "3")}, schritte)
    karte = schirme[3]
    assert any("---" in z for z in karte[1:22]) and any("|" in z for z in karte[1:22]), _text(karte)
    assert "Level 1" in _text(karte[22:]), _text(karte)


@gast
def test_gast_m1erg4(tmp_path):
    """the steps of LIESMICH on m1erg4: sh and c2 into the root and usr disk, a new login shell, cc -O on the EM1024"""
    import gast_as
    kernel = _braucht("K1520_E831_KERNEL")
    c = b'main()\n{\n\tint i, s;\n\tfor (s = 0, i = 1; i <= 100; i++)\n\t\ts += i;\n\tprintf("sum=%d\\n", s);\n}\n'
    schritte = [
        ("/etc/mount /dev/rk1 /usr;/etc/mount /dev/rk3 /mnt;/etc/mount /dev/rk0 /tmp;cat /mnt/LIESMICH\\r", "Text file busy"),
        ("cat /mnt/lib/c2 >/usr/lib/c2\\r", "# "),
        ("cat /mnt/bin/sh >/bin/sh;sync;ls -l /bin/sh\\r", "22062"),
        ("/bin/sh\\r", "# "),
        ("cat /mnt/bin/sh >/bin/sh\\r", "cannot create"),
        ("cd /tmp;PATH=/bin:/usr/bin:.;cc -O -o p p.c && p\\r", "sum=5050"),
    ]
    schirme, t = _sitzung(str(tmp_path / "e"), kernel, "em1024+mapper",
                          {"B": gast_as.disk(gast_as.PLATTEN["usr.hfe"]), "D": _scheibe(tmp_path, "4")}, schritte, {"p.c": c})
    assert not any(w in _text(s) for s in schirme for w in ("No space", "Fatal error")), _text(schirme[-1])
    assert "sum=5050" in _text(schirme[-1]) and _lies(t, "p")[:1] == b"\xe8"


@gast
def test_gast_platte(tmp_path):
    import hdfs
    import hdrun
    kernel = _braucht("K1520_E831_KERNEL")
    arbeit = str(tmp_path / "d")
    os.makedirs(arbeit)
    programm = os.environ.get("G5_PROGRAMME") or hdrun.programm_cache(arbeit)
    c = b'main()\n{\n\tint i, s;\n\tfor (s = 0, i = 1; i <= 100; i++)\n\t\ts += i;\n\tprintf("sum=%d\\n", s);\n}\n'
    csh = b"@ n = 6 * 7\necho n=$n >c.out\n"
    bild = os.path.join(arbeit, "platte.img.gz")
    BAU.bauen(bild, programm, zusatz={"tmp/p.c": (c, 0o644), "tmp/t.csh": (csh, 0o644)}, ergaenzungen=True,
              ausgabe=lambda *a: None)
    schritte = [
        ("cd /tmp;cc -O -o p p.c && p\\r", "sum=5050"),
        ("vi f.txt\\r", "New file"),
        ("ihallo platte\\e:wq\\r", "characters"),
        ("csh t.csh;cat c.out\\r", "n=42"),
        ("hack\\r", "experienced"),
        ("y", "what kind of character"),
        ("t", "welcome to hack"),
        (" Qy Qy Qy", "points"),
    ]
    zeilen = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "login:" 1800000000', "g 10000000", "keys root\\r",
              "g 200000000"] + _schritte_zeilen(schritte) + ["keys sync;sync\\r", "g 200000000"]
    log, haenger = hdrun.emulate(arbeit, zeilen, bild, hdrun.boot_disk(arbeit, kernel), 3600, em="em1024+mapper")
    schirme = cpa.schirme(log)[-len(schritte):]
    assert not haenger, (haenger, cpa.schirm(log))
    assert "Fatal error" not in log, _text(schirme[0])
    fs = hdfs.FS(bild, 1)
    baum = fs.walk()
    assert fs.data(baum["/tmp/f.txt"]) == b"hallo platte\n" and fs.data(baum["/tmp/c.out"]) == b"n=42\n"
    assert any("---" in z for z in schirme[6][1:22]), _text(schirme[6])
    os.remove(bild)


# ---------------------------------------------------------------------------------------------------- guest, FM (plan 71 B)

def _fm(tmp_path, n):
    pfad = M1.bauen(n, str(tmp_path / "scheiben"), laufwerke=("mf3200",), ausgabe=lambda *a: None)[0]
    assert pfad.endswith("_fm.hfe")
    return pfad


def _sitzung_fm(arbeit, kernel, scheibe, schritte, c_dateien=None, c_usr=False, c_ausfuehrbar=()):
    """3-drive variant: A: = the FM disk `scheibe` (/dev/rk1), B: = root, C: = empty disk (/dev/rk0) or the usr disk
    (c_usr) with `c_dateien`.  schritte as _sitzung; a step (None, line) is a debugger line.  -> (screens, log)."""
    import cpa_acht
    import cpa_disk
    import cpa_lauf
    import gast_as
    import gastlauf
    os.makedirs(arbeit)
    boot = cpa_disk.bootdiskette(arbeit, kernel=kernel, com=cpa_acht.konfig_com((2, 0, 1, 3)), variante="acht")
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["root.hfe"]), os.path.join(arbeit, "root.hfe"))
    c = os.path.join(arbeit, "c.hfe")
    if c_usr:
        shutil.copyfile(gast_as.disk(gast_as.PLATTEN["usr.hfe"]), c)
    else:
        gastlauf._create(c, 100)
    for n, b in (c_dateien or {}).items():
        with open(os.path.join(arbeit, n), "wb") as f:
            f.write(b)
        gastlauf._put(c, [os.path.join(arbeit, n)])
        if n in c_ausfuehrbar:
            gast_as._lauf([gast_as.disktool(), "attr", c, n, "--mode", "0755"])
    fm = os.path.join(arbeit, "fm.hfe")
    shutil.copyfile(scheibe, fm)
    zeilen = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 600000000', "eject A", "mount A " + fm,
              "eject B", "mount B " + os.path.join(arbeit, "root.hfe"), "eject C", "mount C " + c, "keys r",
              'gscreen "login:" 600000000', "g 3000000", "keys root\\r", "g 100000000"]
    for tasten, muster in schritte:
        zeilen += [muster] if tasten is None else _schritte_zeilen([(tasten, muster)])
    zeilen += ["keys sync;sync\\r", "g 200000000", "q"]
    skf = os.path.join(arbeit, "lauf.dbg")
    with open(skf, "w") as f:
        f.write("\n".join(zeilen) + "\n")
    b0 = cpa.diskette(arbeit, "b0.hfe", cpa.GIDE_SYS)       # only attached at the start (replaced after the loader)
    c0 = cpa.diskette(arbeit, "c0.hfe", cpa.GIDE_SYS)
    bild = os.path.join(arbeit, "platte.img.gz")
    shutil.copyfile(cpa.GIDE_PLATTE, bild)
    log = os.path.join(arbeit, "lauf.log")
    cmd = [emu.binary("k1520dbg"), "--em", "em1024+mapper", "--rw", "--laderom", "ul4", "--gide=0xD0", "--gide-image", bild,
           "--laufwerke", cpa_disk.LAUFWERKE_8Z, boot, "-b", b0, "-c", c0, "-x", skf]
    with open(log, "w") as lf:
        haenger = cpa_lauf.lauf_ueberwacht(cmd, lf, log, 3600)
    with open(log, errors="replace") as f:
        text = f.read()
    assert not haenger, (haenger, cpa.schirm(text))
    os.remove(bild)
    n = len([1 for t, _ in schritte if t is not None])
    return cpa.schirme(text)[-n:], fm


@gast
def test_gast_fm_m1erg1(tmp_path):
    kernel = _braucht("K1520_E831_KERNEL")
    skript = b"set a=(eins zwei drei)\n@ n = 6 * 7\necho $#a $a[2] n=$n >c.out\n"
    schritte = [
        ("/etc/mount /dev/rk1 /usr;/etc/mount /dev/rk0 /tmp;cd /tmp;cat /usr/etc/profile\\r", "export M1"),
        ("M1=/usr;. /usr/etc/profile;vi f.txt\\r", "New file"),
        ("ihallo aus vi\\e:wq\\r", "characters"),
        ("view f.txt\\r", "Read only"),
        (":q\\r", "# "),
        ("csh t.csh;cat c.out f.txt\\r", "n=42"),
    ]
    schirme, _ = _sitzung_fm(str(tmp_path / "a"), kernel, _fm(tmp_path, "1"), schritte, {"t.csh": skript})
    assert "3 zwei n=42" in _text(schirme[-1]) and "hallo aus vi" in _text(schirme[-1]), _text(schirme[-1])


@gast
def test_gast_fm_m1erg2_3_hack(tmp_path):
    kernel = _braucht("K1520_E831_KERNEL")
    zwei, drei = _fm(tmp_path, "2"), _fm(tmp_path, "3")
    schritte = [
        # the root disk has no cp/echo: `cat >` onto the prepared (executable) file on the /tmp disk
        ("/etc/mount /dev/rk0 /tmp;/etc/mount /dev/rk1 /mnt;cat /mnt/bin/hack >/tmp/hack;cat /mnt/etc/termcap >/tmp/termcap;"
         "sync;/etc/umount /dev/rk1;cat /tmp/marke\\r", "FREIGEGEBEN"),
        (None, "eject A"),
        (None, "mount A " + drei),
        ("/etc/mount /dev/rk1 /mnt;HACKDIR=/mnt;TERM=console;TERMCAP=/tmp/termcap;export HACKDIR TERM TERMCAP;/tmp/hack\\r",
         "experienced"),
        ("y", "what kind of character"),
        ("t", "welcome to hack"),
        # 0..2 times --More--: full moon (hack.main.c) and what the dog does add messages; after the end the shell gets the rest
        (" Qy Qy Qy", "points"),
    ]
    schirme, _ = _sitzung_fm(str(tmp_path / "c"), kernel, zwei, schritte, {"hack": b"", "marke": b"FREIGEGEBEN\n"},
                             c_ausfuehrbar=("hack",))
    karte = schirme[3]
    assert any("---" in z for z in karte[1:22]) and any("|" in z for z in karte[1:22]), _text(karte)
    assert "Level 1" in _text(karte[22:]), _text(karte)


@gast
def test_gast_fm_m1erg4(tmp_path):
    kernel = _braucht("K1520_E831_KERNEL")
    c = b'main()\n{\n\tint i, s;\n\tfor (s = 0, i = 1; i <= 100; i++)\n\t\ts += i;\n\tprintf("sum=%d\\n", s);\n}\n'
    schritte = [       # the steps of LIESMICH, as test_gast_m1erg4; /tmp is on the root disk here
        ("/etc/mount /dev/rk0 /usr;/etc/mount /dev/rk1 /mnt;cat /mnt/LIESMICH\\r", "Text file busy"),
        ("cat /mnt/lib/c2 >/usr/lib/c2\\r", "# "),
        ("cat /mnt/bin/sh >/bin/sh;sync;ls -l /bin/sh\\r", "22062"),
        ("/bin/sh\\r", "# "),
        ("cd /tmp;PATH=/bin:/usr/bin:.;cc -O -o p /usr/p.c && p\\r", "sum=5050"),
    ]
    schirme, _ = _sitzung_fm(str(tmp_path / "e"), kernel, _fm(tmp_path, "4"), schritte, {"p.c": c}, c_usr=True)
    assert not any(w in _text(s) for s in schirme for w in ("No space", "Fatal error")), _text(schirme[-1])
    assert "sum=5050" in _text(schirme[-1])
