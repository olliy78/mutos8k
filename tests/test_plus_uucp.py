"""Plan 65 L5: cu and the V7 uucp programs (mutos-plus/userspace/ergaenzung/{cu,uucp,uux,uulog,uuclean,uucico,uuxqt}).

Host: sources are 7 bit ASCII, erg.json and the shared source folder resolve, external names are unique in 7 characters (the MUTOS cc puts `_`
in front and keeps 8), the test helpers (tools/plus/uucp_lauf.py).
Guest (`gast`, K1520_PLUS=1, K1520_PLUS_KERNEL, emulator project with the Python binding): tools/plus/uucp_lauf.py over CP/A.
  cu: direct line against a host partner (both directions, ~%put, ~%take, ~., console mode as before), missing / locked line.
  uucp: two machines with tty1 of the first wired to tty2 of the second (8N1), login through getty into uucico: text and all 256 byte values
  bit for bit, uulog, uux running a command on the other side, wrong password and silent peer.
The programs must be current (tools/userspace/erg.py bau ... / ablegen).
"""
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

import pfade
from conftest import PROJECT_ROOT

for _d in ("tools", "tools/plus", "tools/userspace", "tools/disks", "tools/kernel"):
    sys.path.insert(0, str(PROJECT_ROOT / _d))

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="cu and uucp are mutos-plus only")
gast = pytest.mark.gast

NETZ = ("uucp", "uux", "uulog", "uuclean", "uucico", "uuxqt")          # the programs of the uucp machines
PROGRAMME = ("cu", "uucp", "uux", "uulog", "uuclean", "uucico", "uuxqt")


def _dir(n):
    return Path(pfade.ort("userspace", "ergaenzung", n))


# ------------------------------------------------------------------------------------------------------------------------- host

def test_quellen_ascii_und_format():
    import erg
    for n in PROGRAMME:
        k = erg.konfig(n)
        assert k["module"] and k["flags"] == "-O -s", n
        for f in sorted(_dir(n).glob("*.[ch]")):
            f.read_bytes().decode("ascii")
        q, koepfe = erg.quellen(n)
        for m in k["module"]:
            assert m in (q if isinstance(q, dict) else {n + ".c": q}), (n, m)


def test_gemeinsame_quellen_im_hash(tmp_path, monkeypatch):
    """A change of a shared module makes the builds of the programs that use it stale (erg.quellhash), others not.  Works on a copy of the folders."""
    import erg
    for n in PROGRAMME:
        shutil.copytree(_dir(n), tmp_path / n, ignore=shutil.ignore_patterns("work", "fertig"))
    monkeypatch.setattr(erg, "pfad", lambda name, *teile: str(tmp_path.joinpath(name, *teile)))
    vorher = {n: erg.quellhash(n) for n in PROGRAMME}
    with open(tmp_path / "uucp" / "ulockf.c", "ab") as f:
        f.write(b"/* x */\n")
    nachher = {n: erg.quellhash(n) for n in PROGRAMME}
    assert {n for n in PROGRAMME if vorher[n] != nachher[n]} == {"uucp", "uux", "uulog", "uucico", "uuxqt"}


def test_externe_namen_eindeutig():
    """Two different global names of one program must differ in their first 7 characters."""
    import erg
    kopf = re.compile(r"^(?:[A-Za-z_][\w \*]*?[ \t\*])?([A-Za-z_]\w*)\s*\([^;{]*\)\s*(?:/\*.*\*/)?\s*$")
    for n in PROGRAMME:
        q, _ = erg.quellen(n)
        texte = q.values() if isinstance(q, dict) else [q]
        namen = set()
        for t in texte:
            for z in t.splitlines():
                m = kopf.match(z)
                if m and m.group(1) not in ("if", "while", "for", "switch", "return", "sizeof"):
                    namen.add(m.group(1))
        kurz = {}
        for x in namen:
            kurz.setdefault(x[:7], set()).add(x)
        assert not {k: v for k, v in kurz.items() if len(v) > 1}, n


def test_hilfen():
    import uucp_lauf as U
    com = U.com_standard()
    neu = U.com_8n1_beide(com)
    i = neu.index(b"M8KCFG")
    assert neu[i + 44:i + 47] == neu[i + 48:i + 51] == bytes([0xC1, 0x44, 0x68]) and sum(neu[i:i + 128]) % 256 == 0
    felder = U.l_sys("zweit").split()
    assert felder[:5] == ["zweit", "Any", "tty1", "9600", "tty1"] and len(felder[5:]) % 2 == 0 and '""' not in felder
    assert U.crypt_v7("geheim").startswith(U.SALZ) and len(U.crypt_v7("geheim")) == 13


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
    import uucp_lauf as U
    return U, open(datei, "rb").read()


def _text():
    return b"".join(b"uucp text line %04d: the quick brown fox jumps over the lazy dog\n" % i for i in range(30))


def _binaer():
    b = bytearray()
    for i in range(16):
        b += bytes((j * 167 + 13 * i) & 0xFF for j in range(256))       # every block a permutation of 0..255
    return bytes(b)


def _cu_gast(tmp_path, U, kern, dateien, rtscts=False):
    wurzel = U.wurzel_platte(str(tmp_path / "root.hfe"), "1wconsole\n02tty1\n02tty2\n")
    usr = U.usr_platte(str(tmp_path / "usr.hfe"), "mutos", U.l_sys("zweit"), nur=("cu",))
    try:
        g = U.S.Gast(str(tmp_path / "g"), kern, dateien, wurzel=wurzel, usr=usr, com=U.com_8n1_beide(U.com_standard(), rtscts))
        g.boot()
    except U.S.Fehlt as e:
        pytest.skip(str(e))
    return g


@gast
def test_cu_gegen_host_partner(tmp_path):
    U, kern = _umgebung()
    datei = b"".join(b"line %02d of the file that cu sends\n" % i for i in range(20))
    fern = b"".join(b"line %02d of the file that cu fetches\n" % i for i in range(60))
    # ~%take comes in at line speed while cu writes to the disk: without flow control the ring of the line overflows beyond ~600 bytes
    # (V_VERLUST), so tty1 runs with RTS/CTS and the partner honours RTS (M8KCFG handshake, plan 65 L4)
    g = _cu_gast(tmp_path, U, kern, {"put.txt": datei, "x": b"x\n"}, rtscts=True)
    try:
        l1 = g.leitung(0, binaer=True)
        p = U.Partner(l1, {"/etc/fern": fern}, gast=g)
        g.anmelden()

        def bis(bedingung, was, max_zyklen=3_000_000_000):
            def f():
                p.lies()
                return bedingung()
            g.warte_bis(f, max_zyklen, chunk=100_000, was=was)

        def tippe(text):
            for ch in text:
                g.tippe(ch, pause=150_000)
                p.lies()

        g.kommando("/bin/stty 2>/usr/tmp/vorher")
        tippe("/usr/bin/cu dir -l /dev/tty1\r")
        g.warte("Connected", 1_000_000_000)
        g.laufe(30_000_000)
        tippe("hallo\r")
        bis(lambda: b"hallo\r" in p.empfangen, "characters cu -> partner")
        assert b"hallo" in bytes(p.empfangen)
        g.warte("hallo", 600_000_000)                                       # the echo of the partner (cu has no local echo)
        l1.sende(b"gruss vom host\r\n")
        bis(lambda: "gruss vom host" in g.bild(), "characters partner -> console")
        tippe("~%put /mnt/put.txt /remote\r")
        bis(lambda: p.dateien.get("/remote") is not None and p.cat_ziel is None and len(p.dateien["/remote"]) >= len(datei), "~%put")
        assert bytes(p.dateien["/remote"]) == datei
        g.laufe(30_000_000)
        tippe("~%take /etc/fern /usr/tmp/geholt\r")
        g.laufe(100_000_000)
        bis(lambda: b"~>" in bytes(p.empfangen), "~%take command")
        g.laufe(300_000_000)
        tippe("~.\r")
        g.warte("Disconnected", 1_000_000_000)
        g.laufe(100_000_000)
        g.kommando("/bin/stty 2>/usr/tmp/nachher")
        aus = U.holen(g, str(tmp_path / "aus"))
        assert Path(aus, "tmp", "geholt").read_bytes() == fern
        vorher, nachher = Path(aus, "tmp", "vorher").read_bytes(), Path(aus, "tmp", "nachher").read_bytes()
        assert vorher and vorher == nachher, (vorher, nachher)
        assert not list(Path(aus, "spool", "uucp").glob("LCK*")) and not list(Path(aus, "spool", "uucp").glob("LTMP*"))
    finally:
        g.ende()


@gast
def test_cu_fehlende_und_gesperrte_leitung(tmp_path):
    U, kern = _umgebung()
    g = _cu_gast(tmp_path, U, kern, {"x": b"x\n"})
    try:
        g.anmelden()
        g.kommando("/usr/bin/cu dir -l /dev/tty7")
        assert "/dev/tty7 does not exist" in g.bild(), g.bild()
        g.kommando("cat /mnt/x >/usr/spool/uucp/LCK..tty1")
        g.kommando("/usr/bin/cu dir -l /dev/tty1")
        assert "Connect failed: line locked" in g.bild(), g.bild()
        g.kommando("/usr/bin/cu dir")
        assert "/dev/cul0 does not exist" in g.bild(), g.bild()
    finally:
        g.ende()


def _paar(tmp_path, U, kern, kennwort_in_l_sys="geheim"):
    """(Paar, a, b): a = the calling machine `mutos`, b = `zweit` with getty on tty2."""
    com = U.com_8n1_beide(U.com_standard())
    wa = U.wurzel_platte(str(tmp_path / "a_root.hfe"), "1wconsole\n02tty1\n02tty2\n")
    wb = U.wurzel_platte(str(tmp_path / "b_root.hfe"), "1wconsole\n02tty1\n12tty2\n")
    ua = U.usr_platte(str(tmp_path / "a_usr.hfe"), "mutos", U.l_sys("zweit", kennwort_in_l_sys),
                      extra={"tmp/text": (_text(), 0o666), "tmp/bin256": (_binaer(), 0o666), "tmp/lokal": (b"uux was here\n", 0o666)}, nur=NETZ)
    ub = U.usr_platte(str(tmp_path / "b_usr.hfe"), "zweit", U.l_sys("mutos"), nur=NETZ)
    try:
        a = U.S.Gast(str(tmp_path / "a"), kern, {"x": b"x\n"}, wurzel=wa, usr=ua, com=com)
        a.boot()
        b = U.S.Gast(str(tmp_path / "b"), kern, {"x": b"x\n"}, wurzel=wb, usr=ub, com=com)
        b.boot()
    except U.S.Fehlt as e:
        pytest.skip(str(e))
    paar = U.Paar(a, b)
    a.anmelden()
    U.zum_mehrbenutzer(b, (paar.lb,))
    paar.lb.puffer.clear()
    return paar, a, b


@gast
def test_uucp_uebertragung_uulog_uux(tmp_path):
    U, kern = _umgebung()
    paar, a, b = _paar(tmp_path, U, kern)
    try:
        paar.kommando(a, "cd /usr/tmp")
        paar.kommando(a, "/usr/bin/uucp -r text bin256 zweit!/usr/tmp")
        t = paar.kommando(a, "/usr/lib/uucp/uucico -r1 -szweit", max_zyklen=6_000_000_000)
        paar.laufe(300_000_000)
        n = len(_text()) + len(_binaer())
        print("uucp: %d bytes, %d machine cycles = %.0f s, %.0f B/s incl. login; on the line %s" % (n, t, t / 2457600, n / (t / 2457600), paar.zaehler))
        daten = [k for k, z in paar.verlauf if z > 200]          # without the login chat and the handshake
        if daten:
            d = (daten[-1] - daten[0]) / 2457600
            print("uucp: transfer phase %.0f s, %.0f B/s" % (d, n / d))
        paar.kommando(a, "/usr/bin/uux 'zweit!lpr !/usr/tmp/lokal'", max_zyklen=6_000_000_000)      # starts uucico itself
        paar.laufe(1_500_000_000)
        paar.kommando(a, "/usr/bin/uulog -szweit >/usr/tmp/uulog")
        aa = U.holen(a, str(tmp_path / "aus_a"))
        bb = U.holen(b, str(tmp_path / "aus_b"))
        assert Path(bb, "tmp", "text").read_bytes() == _text()
        assert Path(bb, "tmp", "bin256").read_bytes() == _binaer()
        assert Path(bb, "tmp", "lpraus").read_bytes() == b"uux was here\n"
        log = Path(aa, "tmp", "uulog").read_text()
        assert "SUCCEEDED (call to zweit )" in log and "REQUEST" in log, log
        for p in (aa, bb):
            assert not list(Path(p, "spool", "uucp").glob("LCK*")), list(Path(p, "spool", "uucp").iterdir())
    finally:
        a.ende()
        b.ende()


@gast
def test_uucp_falsches_kennwort_und_keine_antwort(tmp_path):
    U, kern = _umgebung()
    paar, a, b = _paar(tmp_path, U, kern, kennwort_in_l_sys="falsch")
    try:
        paar.kommando(a, "cd /usr/tmp")
        paar.kommando(a, "/usr/bin/uucp -r text zweit!/usr/tmp")
        paar.kommando(a, "/usr/lib/uucp/uucico -r1 -szweit", max_zyklen=6_000_000_000)
        aa = U.holen(a, str(tmp_path / "aus_falsch"))
        log = Path(aa, "spool", "uucp", "LOGFILE").read_text()
        assert "HANDSHAKE TIMEOUT" in log and not list(Path(aa, "spool", "uucp").glob("LCK*")), log
    finally:
        a.ende()
        b.ende()


@gast
def test_uucp_gegenstelle_stumm(tmp_path):
    U, kern = _umgebung()
    paar, a, b = _paar(tmp_path, U, kern)
    try:
        paar.an = False
        paar.kommando(a, "cd /usr/tmp")
        paar.kommando(a, "/usr/bin/uucp -r text zweit!/usr/tmp")
        paar.kommando(a, "/usr/lib/uucp/uucico -r1 -szweit", max_zyklen=6_000_000_000)
        aa = U.holen(a, str(tmp_path / "aus"))
        log = Path(aa, "spool", "uucp", "LOGFILE").read_text()
        assert "LOGIN" in log and "FAILED (call to zweit )" in log, log
        assert not list(Path(aa, "spool", "uucp").glob("LCK*"))
    finally:
        a.ende()
        b.ende()


def test_langer_linkbefehl_als_skript():
    """A link command typed at the console must fit into one input line (256 characters): for uucico it goes into lk.sh (floppy build)."""
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
    import uspace
    for n, lang in ((3, False), (30, True)):
        sitzungen = uspace.bau_plan("x", {"modul%02d.c" % i: "int v%d;\n" % i for i in range(n)})[0]
        _suffix, q, befehle, _rueck = sitzungen[0]
        assert ("lk.sh" in q) == lang
        link = [b for b in befehle if "lk.sh" in b or "cc -s -o x " in b]
        assert len(link) == 1 and len(link[0]) < 256, link
