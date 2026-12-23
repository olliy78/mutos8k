"""Plan 65 L5: G-Kermit 2.01 (mutos-plus/userspace/ergaenzung/gkermit, GPL-2.0-or-later).

Host: sources 7 bit ASCII, names unique as the MUTOS tools see them, licence text and headers unchanged, modification notices, the
folder builds on the host without -DMUTOS and two such programs talk to each other.
Guest (`gast`, K1520_PLUS=1, K1520_PLUS_KERNEL, emulator project): tools/plus/kermit_lauf.py over CP/A.  The partner is G-Kermit built
on the host from the unchanged sources; on the guest side the user logs in on the line and runs gkermit there.
"""
import collections
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import pfade
from conftest import PROJECT_ROOT

for _d in ("tools", "tools/plus", "tools/userspace", "tools/disks", "tools/kernel"):
    sys.path.insert(0, str(PROJECT_ROOT / _d))

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="gkermit is mutos-plus only")
gast = pytest.mark.gast

COPYING_SHA = "b8a2f73f743dc1a51aff23f1aacbca4b868564db52496fa3c0caba755bfd1eaf"
MODULE = ("gkermit.c", "gcmdline.c", "gunixio.c", "gproto.c")
GEAENDERT = ("gkermit.h", "gunixio.c", "gproto.c", "gproto.w")


def _dir():
    return Path(pfade.ort("userspace", "ergaenzung", "gkermit"))


# ------------------------------------------------------------------------------------------------------------------------- host

def test_quellen_ascii_lizenz_vermerke():
    d = _dir()
    for f in d.iterdir():
        if f.is_file():
            f.read_bytes().decode("ascii")
    assert hashlib.sha256((d / "COPYING").read_bytes()).hexdigest() == COPYING_SHA
    for f in MODULE + ("gkermit.h", "gproto.w", "gwart.c"):
        t = (d / f).read_text()
        assert "Columbia University" in t and ("General Public License" in t or "GNU Kermit" in t), f
        assert ("MODIFIED 2026-12-23" in t) == (f in GEAENDERT), f
        if f not in GEAENDERT:
            assert "mutos-plus" not in t, f
    h = (d / "HERKUNFT").read_text()
    import kermit_lauf as K
    assert K.ARCHIV_SHA in h and "GPL-2.0-or-later" in h


def test_namen_wie_die_mutos_werkzeuge():
    """Macros are significant to 8 characters, external names to 7 (`_` in front)."""
    d = _dir()
    makros, namen = set(), set()
    for f in MODULE + ("gkermit.h",):
        t = re.sub(r"/\*.*?\*/", " ", (d / f).read_text(), flags=re.S)
        makros.update(re.findall(r"^#define\s+(\w+)", t, re.M))
        assert not re.findall(r"^[ \t]+#", t, re.M), "%s: indented preprocessor line (V7 cpp)" % f
        t = re.sub(r'"(\\.|[^"\\\n])*"|\'(\\.|[^\'\\\n])*\'', "0", t)
        namen.update(re.findall(r"\b[A-Za-z_]\w*", t))
    for menge, n in ((makros, 8), (namen - makros, 7)):
        kurz = collections.defaultdict(list)
        for x in menge:
            kurz[x[:n]].append(x)
        assert not {k: v for k, v in kurz.items() if len(v) > 1}, n


@pytest.mark.skipif(shutil.which("gcc") is None, reason="no gcc")
def test_ordner_baut_ohne_mutos_und_uebertraegt(tmp_path):
    """Without -DMUTOS the folder behaves like the original: two host programs over two pipes (-X: external protocol)."""
    d = _dir()
    prog = str(tmp_path / "gkermit")
    subprocess.run(["gcc", "-std=gnu89", "-w", "-DPOSIX", "-o", prog] + [str(d / f) for f in MODULE], check=True)
    (tmp_path / "von").mkdir()
    (tmp_path / "nach").mkdir()
    daten = bytes(range(256)) * 20
    (tmp_path / "von" / "datei").write_bytes(daten)
    r1, w1 = os.pipe()
    r2, w2 = os.pipe()
    s = subprocess.Popen([prog, "-Xi", "-s", "datei"], stdin=r2, stdout=w1, cwd=tmp_path / "von")
    e = subprocess.Popen([prog, "-Xi", "-r"], stdin=r1, stdout=w2, cwd=tmp_path / "nach")
    os.close(w1)
    os.close(w2)
    # r1 and r2 stay open until both have ended: a serial line has no SIGPIPE when the peer exits first (red under load otherwise)
    assert s.wait(timeout=60) == 0 and e.wait(timeout=60) == 0
    os.close(r1)
    os.close(r2)
    assert (tmp_path / "nach" / "datei").read_bytes() == daten


def test_stoerung():
    import kermit_lauf as K
    s = K.Stoerung(kippen=(1,), streichen={3: 2})
    assert s(b"ab") + s(b"cdefg") == b"a" + bytes([ord("b") ^ 4]) + b"cfg"
    assert (s.gekippt, s.gestrichen) == (1, 2)


# ------------------------------------------------------------------------------------------------------------------------- guest

def _umgebung():
    if os.environ.get("K1520_PLUS") != "1":
        pytest.skip("set K1520_PLUS=1")
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    if shutil.which("gcc") is None:
        pytest.skip("no gcc")
    import kermit_lauf as K
    return K, open(datei, "rb").read()


def _text(zeilen=40):
    return b"".join(b"kermit text line %04d:\tthe quick brown fox jumps over the lazy dog ~~~~~~~~~~##&\n" % i for i in range(zeilen))


def _binaer(kib=4):
    """All 256 byte values in every 256 byte block, plus runs (repeat compression) and runs of control characters."""
    b = bytearray()
    for i in range(kib * 4):
        b += bytes((j * 167 + 13 * i) & 0xFF for j in range(256))
    b[100:300] = bytes(200)
    b[300:400] = b"\r" * 50 + b"\xff" * 50
    b += bytes(range(256))
    return bytes(b)


# a line longer than the screen width and a tab: shows whether gkermit restored width and tab mode of the line
PROBE = b"A" * 100 + b"\tB\n"


def _wiederholt(gesendet):
    """The guest answered a bad or missing packet by sending its previous packet again (G-Kermit repeats, it does not NAK here)."""
    return re.search(rb"(\x01[^\x01\r]*\r)\1", gesendet) is not None


class Aufbau:
    """Machine with getty on tty1 and tty2, a login shell on line `leitung` in /usr/tmp, the console logged in for taking the disk out."""

    def __init__(self, tmp_path, leitung, gastdateien):
        K, kern = _umgebung()
        self.K, self.tmp = K, tmp_path
        self.prog = K.host_bauen(str(tmp_path / "hostbau"))[0]
        self.host = tmp_path / "host"
        self.host.mkdir()
        U = K.U
        wurzel = U.wurzel_platte(str(tmp_path / "root.hfe"), "1wconsole\n12tty1\n12tty2\n")
        dateien = dict(gastdateien)
        dateien["probe"] = PROBE
        usr = K.usr_platte(str(tmp_path / "usr.hfe"), dateien)
        try:
            self.g = U.S.Gast(str(tmp_path / "g"), kern, {"x": b"x\n"}, wurzel=wurzel, usr=usr, com=U.com_8n1_beide(U.com_standard(), True))
            self.g.boot()
        except U.S.Fehlt as e:
            pytest.skip(str(e))
        self.s = K.Sitzung(self.g, leitung)
        U.zum_mehrbenutzer(self.g, (self.s.l,))
        self.s.an()
        self.s.kommando("cd /usr/tmp")
        self.vorher = self.modus()

    def modus(self):
        return self.s.kommando("/bin/stty"), self.s.kommando("cat probe")

    def pruefe_modus(self):
        nachher = self.modus()
        assert nachher == self.vorher, (self.vorher, nachher)

    def zum_gast(self, hostargs, gastbefehl="gkermit -r", **kw):
        return self.s.uebertrage(gastbefehl, self.prog, hostargs, str(self.host), b"READY TO RECEIVE", **kw)

    def vom_gast(self, gastbefehl, hostargs=("-r",), **kw):
        return self.s.uebertrage(gastbefehl, self.prog, list(hostargs), str(self.host), b"READY TO SEND", **kw)

    def platte(self):
        return Path(self.K.U.holen(self.g, str(self.tmp / "aus")))

    def ende(self):
        self.g.ende()


def _dauer(was, n, zyklen):
    print("gkermit %s: %d bytes, %d machine cycles = %.0f s, %.0f B/s" % (was, n, zyklen, zyklen / 2457600, n / (zyklen / 2457600)))


@gast
def test_tty1_beide_richtungen_mehrere_dateien_durchsatz(tmp_path):
    text, binaer, gross = _text(), _binaer(), _binaer(24)
    a = Aufbau(tmp_path, 0, {"gtext": text, "gbin": binaer, "ggross": gross})
    try:
        (a.host / "htext").write_bytes(text)
        (a.host / "hbin").write_bytes(binaer)
        (a.host / "hgross").write_bytes(gross)
        st, z = a.zum_gast(["-s", "htext", "hbin"])                     # two files in one call, to the guest
        assert (st, a.s.host_rc) == (0, 0)
        st, z = a.vom_gast("gkermit -s gtext gbin")                     # and back
        assert (st, a.s.host_rc) == (0, 0)
        assert (a.host / "gtext").read_bytes() == text and (a.host / "gbin").read_bytes() == binaer
        st, z = a.zum_gast(["-s", "hgross"])
        assert st == 0
        _dauer("host -> guest tty1", len(gross), z)
        st, z = a.vom_gast("gkermit -s ggross")
        assert st == 0 and (a.host / "ggross").read_bytes() == gross
        _dauer("guest -> host tty1", len(gross), z)
        a.pruefe_modus()
        t = a.platte() / "tmp"
        assert t.joinpath("htext").read_bytes() == text
        assert t.joinpath("hbin").read_bytes() == binaer
        assert t.joinpath("hgross").read_bytes() == gross
    finally:
        a.ende()


@gast
def test_tty2_ohne_rts_mit_vorgabe_paketlaenge(tmp_path):
    binaer = _binaer(8)
    a = Aufbau(tmp_path, 1, {"gbin": binaer})
    try:
        (a.host / "hbin").write_bytes(binaer)
        st, z = a.zum_gast(["-s", "hbin"])
        assert (st, a.s.host_rc) == (0, 0)
        _dauer("host -> guest tty2", len(binaer), z)
        assert not _wiederholt(a.s.gesendet), "the guest repeated a packet: characters were lost"
        st, z = a.vom_gast("gkermit -s gbin")
        assert (st, a.s.host_rc) == (0, 0) and (a.host / "gbin").read_bytes() == binaer
        _dauer("guest -> host tty2", len(binaer), z)
        a.pruefe_modus()
        assert (a.platte() / "tmp" / "hbin").read_bytes() == binaer
    finally:
        a.ende()


@gast
def test_leitungsfehler_wiederholung(tmp_path):
    binaer = _binaer(4)
    a = Aufbau(tmp_path, 0, {"gbin": binaer})
    try:
        K = a.K
        (a.host / "hbin").write_bytes(binaer)
        hin = K.Stoerung(kippen=(800, 2600), streichen={1500: 1, 3500: 7})
        st, _ = a.zum_gast(["-s", "hbin"], stoerung_hin=hin, max_zyklen=6_000_000_000)
        assert (st, a.s.host_rc) == (0, 0)
        assert (hin.gekippt, hin.gestrichen) == (2, 8), (hin.gekippt, hin.gestrichen, hin.pos)
        assert _wiederholt(a.s.gesendet), "no packet repeated by the guest"
        her = K.Stoerung(kippen=(900,), streichen={2500: 3})          # guest -> host: data packets
        hin = K.Stoerung(kippen=(60,))                                # host -> guest: an acknowledgement
        st, _ = a.vom_gast("gkermit -s gbin", stoerung_hin=hin, stoerung_her=her, max_zyklen=6_000_000_000)
        assert (st, a.s.host_rc) == (0, 0) and (a.host / "gbin").read_bytes() == binaer
        assert (her.gekippt, her.gestrichen, hin.gekippt) == (1, 3, 1), (her.pos, hin.pos)
        a.pruefe_modus()
        assert (a.platte() / "tmp" / "hbin").read_bytes() == binaer
    finally:
        a.ende()


@gast
def test_abbruch_der_gegenstelle(tmp_path):
    binaer = _binaer(8)
    a = Aufbau(tmp_path, 0, {"gbin": binaer})
    try:
        (a.host / "hbin").write_bytes(binaer)
        st, z = a.zum_gast(["-s", "hbin"], abbrechen=3000, max_zyklen=6_000_000_000)
        print("receive: gave up after %.0f s" % (z / 2457600))
        assert st != 0
        a.pruefe_modus()
        st, z = a.vom_gast("gkermit -s gbin", abbrechen=3000, max_zyklen=6_000_000_000)
        print("send: gave up after %.0f s" % (z / 2457600))
        assert st != 0
        a.pruefe_modus()
        ab = len(a.s.text)                                               # three ^C typed at a waiting gkermit
        a.s.tippe("gkermit -r;echo C\"\"C=$?\r")
        a.s.warte(b"READY TO RECEIVE", ab)
        a.s.l.sende(b"\x03\x03\x03")
        a.s.warte(b"CC=1", ab, max_zyklen=600_000_000)
        a.s.warte(b"# ", ab + a.s.sieben(ab).index(b"CC=1"))
        a.pruefe_modus()
        assert not (a.platte() / "tmp" / "hbin").exists(), "the partial file must be removed"
    finally:
        a.ende()


@gast
def test_vorhandene_zieldatei_und_lange_namen(tmp_path):
    alt = b"old contents\n"
    neu = b"new contents %d\n"
    lang = "abcdefghij.txt"                                              # 14 characters: NAME.~1~ does not fit
    a = Aufbau(tmp_path, 0, {"ziel": alt, lang: alt, "weg": alt})
    try:
        for n in ("ziel", lang, "weg", "averylongfilename.dat"):
            (a.host / n).write_bytes(neu % len(n))
        st, _ = a.zum_gast(["-s", "ziel", lang, "averylongfilename.dat"])
        assert st == 0
        st, _ = a.zum_gast(["-s", "weg"], gastbefehl="gkermit -wr")
        assert st == 0
        a.pruefe_modus()
        t = a.platte() / "tmp"
        assert t.joinpath("ziel").read_bytes() == neu % 4 and t.joinpath("ziel.~1~").read_bytes() == alt
        assert t.joinpath(lang).read_bytes() == neu % 14 and t.joinpath("abcdefghij.~1~").read_bytes() == alt
        assert t.joinpath("weg").read_bytes() == neu % 3 and not t.joinpath("weg.~1~").exists()
        assert t.joinpath("averylongfilen").read_bytes() == neu % 21
    finally:
        a.ende()
