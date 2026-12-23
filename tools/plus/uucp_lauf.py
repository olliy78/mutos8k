#!/usr/bin/env python3
"""Plan 65 L5: guest runs of cu and the uucp programs over the serial lines of the emulator (CP/A, seriell_lauf.Gast).

  umgebung(arbeit, name, ...) -> (root disk, usr disk) for one machine
      root: the root disk of the emulator project plus /dev/tty2, pwd cmp rm tee echo (cmd disk / checked-in builds), an account for the
            uucp login (shell /usr/lib/uucp/uucico), /etc/ttys with the line of the calling side disabled
      usr:  a fresh disk mounted on /usr with the uucp programs, /usr/lib/uucp/{L.sys,L-devices,L-dialcodes,USERFILE,MYNAME} and the spool
            (the usr disk of the MUTOS set has 4 KB free)
  com_8n1_beide(com)          M8KBOOT.COM with tty1 and tty2 set to 8N1 (the packet protocol needs 8 bit lines)
  Paar(a, b)                  two machines stepped in turns, line tty1 (X6) of `a` wired to tty2 (X5) of `b`
  Partner(leitung)            a host partner for cu: echoes and answers the commands cu types for ~%put / ~%take
  holen(gast, ordner)         the usr disk of a machine after `sync`, taken apart with the DiskTool

The programs must be built before (tools/userspace/erg.py bau uucp uux uuxqt uulog uuclean uucico cu); the checked-in builds are used.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
for _d in (HIER, TOOLS, os.path.join(TOOLS, "kernel"), os.path.join(TOOLS, "userspace"), os.path.join(TOOLS, "disks")):
    sys.path.insert(0, _d)
import emu  # noqa: E402
import erg  # noqa: E402
import gast_as  # noqa: E402
import gastlauf  # noqa: E402
import seriell_lauf as S  # noqa: E402
import wurzel_tty2 as W  # noqa: E402

BINAER = ("uucp", "uux", "uulog", "cu")                 # /usr/bin
LIBPROG = ("uucico", "uuxqt", "uuclean")                # /usr/lib/uucp
WURZEL_PROG = ("pwd", "cmp", "rm", "echo", "mkdir")     # from the cmd disk into /bin (popen("pwd"), tests)
KENNWORT = "geheim"
SALZ = "ab"


def crypt_v7(wort, salz=SALZ):
    """The V7 crypt() of `wort` (perl of the host; the system crypt is the same DES scheme)."""
    return subprocess.run(["perl", "-e", "print crypt($ARGV[0], $ARGV[1])", wort, salz], capture_output=True, text=True, check=True).stdout


def l_sys(ziel, kennwort=KENNWORT):
    """L.sys line: direct line tty1, login chat of the MUTOS getty and login.  `ogin:--ogin:` = wait for the prompt; if it does not come (it was
    printed before the line was opened), send an empty line and wait again.  (V7 has no notation for "send nothing": `""` would be sent.)"""
    return "%s Any tty1 9600 tty1 ogin:--ogin: nuucp ssword: %s\n" % (ziel, kennwort)


def _info(name, art, mode):
    return ("fs=wega_mutos\nname=%s\nart=%s\nmode=%07o\nuid=0\ngid=0\nnlink=1\nmtime=536457600\natime=536457600\nctime=536457600\n"
            % (name, art, mode))


def _baum(ordner, ordnernamen, dateien):
    """Write a tree with .fileinfo side files: ordnernamen {path: mode}, dateien {path: (bytes, mode)}."""
    for d, mode in sorted(ordnernamen.items()):
        os.makedirs(os.path.join(ordner, d), exist_ok=True)
        with open(os.path.join(ordner, d + ".fileinfo"), "w") as f:
            f.write(_info(d, "d", 0o40000 | mode))
    for p, (b, mode) in dateien.items():
        with open(os.path.join(ordner, p), "wb") as f:
            f.write(b)
        with open(os.path.join(ordner, p + ".fileinfo"), "w") as f:
            f.write(_info(p, "-", 0o100000 | mode))


def programme(namen=BINAER + LIBPROG):
    """{name: binary} of the checked-in (or current work) builds."""
    r = {}
    for n in namen:
        with open(erg.bereitstellen(n), "rb") as f:
            r[n] = f.read()
    return r


def usr_platte(ziel, myname, systeme, extra=None, userfile=None, nur=None):
    """A disk for /usr: uucp programs and data.  systeme: text of L.sys."""
    prog = programme(nur or BINAER + LIBPROG)
    d = {}
    for n, b in prog.items():
        d[("lib/uucp/" if n in LIBPROG else "bin/") + n] = (b, 0o755)
    d["lib/uucp/L.sys"] = (systeme.encode(), 0o644)
    d["lib/uucp/L-devices"] = (b"tty1 0 9600\n", 0o644)
    d["lib/uucp/L-dialcodes"] = (b"", 0o644)
    d["lib/uucp/USERFILE"] = ((userfile or "nuucp, /usr/tmp /usr/spool/uucppublic\n, /usr/tmp /usr/spool/uucppublic\n").encode(), 0o644)
    d["lib/uucp/MYNAME"] = ((myname + "\n").encode(), 0o644)
    # the remote command of the uux test: uuxqt allows lpr; this stand-in appends the file to /usr/tmp/lpraus
    d["bin/lpr"] = (b"cat $* >>/usr/tmp/lpraus\n", 0o755)
    d.update(extra or {})
    ordner = {"bin": 0o755, "lib": 0o755, "lib/uucp": 0o755, "spool": 0o755, "spool/uucp": 0o777, "spool/uucp/.XQTDIR": 0o777,
              "spool/uucppublic": 0o777, "tmp": 0o777}
    with tempfile.TemporaryDirectory(prefix="uucp_usr_") as tmp:
        _baum(tmp, ordner, d)
        gastlauf._create(ziel, 120)
        rc, o = gast_as._lauf([gast_as.disktool(), "put", ziel, tmp])
        if rc:
            raise RuntimeError("put: " + o)
    W.disktool("check", ziel, "--full")
    return ziel


def cmd_holen(namen, ordner):
    r = {}
    for n in namen:
        W.disktool("get", emu.mutos_disk("a5120_mutos8000_cmd_mfm.hfe"), "bin/" + n, "--to", ordner)
        with open(os.path.join(ordner, "bin", n), "rb") as f:
            r[n] = f.read()
    return r


def wurzel_platte(ziel, ttys, kennwort=KENNWORT, mit_tee=True):
    """The root disk: /dev/tty2, programs in /bin, the uucp login account, /etc/ttys = `ttys`."""
    quelle = emu.mutos_disk("a5120_mutos8000_root_mfm.hfe")
    with tempfile.TemporaryDirectory(prefix="uucp_wurzel_") as tmp:
        kopie = os.path.join(tmp, "quelle.hfe")
        shutil.copyfile(quelle, kopie)
        ordner = os.path.join(tmp, "baum")
        W.disktool("get", kopie, "--to", ordner)
        W.anpassen(ordner)
        prog = cmd_holen(WURZEL_PROG, os.path.join(tmp, "cmd"))
        if mit_tee:
            with open(erg.bereitstellen("tee"), "rb") as f:
                prog["tee"] = f.read()
        for n, b in prog.items():
            p = os.path.join(ordner, "bin", n)
            with open(p, "wb") as f:
                f.write(b)
            with open(p + ".fileinfo", "w") as f:
                f.write(_info("bin/" + n, "-", 0o100755))
        with open(os.path.join(ordner, "etc", "passwd"), "ab") as f:
            f.write(("nuucp:%s:5:1::/usr/spool/uucppublic:/usr/lib/uucp/uucico\n" % crypt_v7(kennwort)).encode())
        with open(os.path.join(ordner, "etc", "ttys"), "w") as f:
            f.write(ttys)
        boot = os.path.join(tmp, "boot.bin")
        W.disktool("boot-get", kopie, boot)
        neu = os.path.join(tmp, "neu.hfe")
        W.disktool("create", neu, "--fs", W.FS, "--inodes", W.INODES, "--blocks", W.BLOECKE)
        W.disktool("boot-put", neu, boot)
        W.disktool("put", neu, ordner)
        W.disktool("check", neu, "--full")
        shutil.copyfile(neu, ziel)
    return ziel


def com_8n1_beide(com, rtscts=False):
    """M8KBOOT.COM with tty1 and tty2 at 8N1; rtscts: RTS/CTS on tty1 (patch block bytes 44..46 and 48..50 = WR3, WR4, WR5; checksum fixed)."""
    i = com.find(b"M8KCFG")
    assert i >= 0 and com.count(b"M8KCFG") == 1
    b = bytearray(com)
    b[i + 44:i + 47] = bytes([0xE1, 0x44, 0xEA] if rtscts else [0xC1, 0x44, 0x68])
    b[i + 48:i + 51] = bytes([0xC1, 0x44, 0x68])
    b[i + 127] = (-sum(b[i:i + 127])) % 256
    return bytes(b)


def com_standard():
    import pfade
    with open(pfade.ort("mutos_io", "cpa", "m8kboot.com"), "rb") as f:
        return f.read()


def zum_mehrbenutzer(g, leitungen=()):
    """Mount the work disks in the single user session, end it (^Z) and log in as root on the console; wait for `login: ` on `leitungen`."""
    g.anmelden()
    g.e.key_press(ord("z"), False, True)
    g.laufe(300_000)
    g.e.key_release(ord("z"))
    g.laufe(300_000)
    g.warte_bis(lambda: all(b"login: " in _sieben(l) for l in leitungen), 3_000_000_000, was="login: on the lines")
    g.warte("login: ", 3_000_000_000)
    g.laufe(20_000_000)
    g.tippe("root\r")
    g.laufe(100_000_000)


def _sieben(leitung):
    return bytes(b & 0x7F for b in leitung.puffer)


class Paar:
    """Two machines in turns; bytes from tty1 of `a` go to tty2 of `b` and back (both lines 8N1).  `an` = False: the cable is pulled."""

    def __init__(self, a, b):
        self.a, self.b = a, b
        self.la = a.leitung(0, binaer=True)
        self.lb = b.leitung(1, binaer=True)
        self.an = True
        self.zaehler = [0, 0]                   # bytes a -> b, b -> a
        self.mit = [bytearray(), bytearray()]   # the bytes themselves (for failure reports)
        self.takt = 0                           # machine cycles run by laufe()
        self.verlauf = []                       # (cycles, bytes a -> b) whenever bytes went a -> b: for the throughput of a transfer

    def laufe(self, zyklen, chunk=100_000):
        fertig = 0
        while fertig < zyklen:
            self.a.laufe(chunk, chunk=chunk)
            self.b.laufe(chunk, chunk=chunk)
            fertig += chunk
            self.takt += chunk
            self.pumpe()

    def pumpe(self):
        for k, (quelle, ziel) in enumerate(((self.la, self.lb), (self.lb, self.la))):
            if quelle.puffer:
                if self.an:
                    ziel.sende(bytes(quelle.puffer))
                    self.zaehler[k] += len(quelle.puffer)
                    self.mit[k] += quelle.puffer
                    if k == 0:
                        self.verlauf.append((self.takt, self.zaehler[0]))
                quelle.puffer.clear()

    def warte(self, gast, text, max_zyklen):
        fertig = 0
        while fertig < max_zyklen:
            self.laufe(1_000_000)
            fertig += 1_000_000
            if text in gast.bild():
                return fertig
        raise TimeoutError("%r not on the screen:\n--a--\n%s\n--b--\n%s" % (text, self.a.bild(), self.b.bild()))

    def tippe(self, gast, text):
        for ch in text:
            code = S.ENTER if ch == "\r" else ord(ch)
            umsch = ch.isupper() or ch in '!"#$%&()*+:<>?_^|{}~'
            gast.e.key_press(code, umsch, False)
            self.laufe(300_000)
            gast.e.key_release(code)
            self.laufe(300_000)

    def kommando(self, gast, text, max_zyklen=3_000_000_000):
        gast.nr += 1
        marke = "ENDE%02d" % gast.nr
        self.tippe(gast, "%s;cat /mnt/e%02d\r" % (text, gast.nr))
        return self.warte(gast, marke, max_zyklen)


def holen(g, ordner):
    """`sync`, take the usr disk (drive B) out of machine `g` and take it apart into `ordner`.  -> ordner"""
    g.tippe("sync;sync\r")
    g.laufe(60_000_000)
    g.e.unmount_disk(1)
    shutil.rmtree(ordner, ignore_errors=True)
    W.disktool("get", g.pfade["B"], "--to", ordner)
    return ordner


class Partner:
    """The host end of a line for cu: echoes what it receives (like a remote shell) and runs the two command lines cu types for
    ~%put (`stty -echo;cat >FILE;stty echo`, data, EOF) and ~%take (`echo '~>:'DEST;tee /dev/null <SRC;echo '~>'`)."""

    def __init__(self, leitung, dateien=None, eof=b"\x04", gast=None):
        self.g = gast                           # with a Gast: ~%take data is sent only while the guest holds RTS (line 0)
        self.l = leitung
        self.dateien = dict(dateien or {})      # name on the partner -> bytes
        self.eof = eof
        self.empfangen = bytearray()            # everything received from cu (7 bit)
        self.zeile = bytearray()
        self.cat_ziel = None
        self.echo = True

    def lies(self):
        self.l.lies()
        neu = bytes(b & 0x7F for b in self.l.puffer)
        self.l.puffer.clear()
        self.empfangen += neu
        for b in neu:
            c = bytes([b])
            if self.cat_ziel is not None:
                if c == self.eof:
                    self.cat_ziel = None
                else:
                    self.dateien[self.cat_ziel] += c
                continue
            if c in (b"\r", b"\n"):
                self._befehl(bytes(self.zeile))
                self.zeile.clear()
            else:
                self.zeile += c
                if self.echo:
                    self.l.sende(c)

    def _befehl(self, z):
        z = z.strip()
        if not z:
            return
        if self.echo:
            self.l.sende(b"\r\n")
        if z.startswith(b"stty -echo;cat >") and z.endswith(b";stty echo"):
            ziel = z[len(b"stty -echo;cat >"):-len(b";stty echo")].decode("latin-1").strip()
            self.cat_ziel = ziel
            self.dateien[ziel] = bytearray()
        elif z.startswith(b"echo '~>:'"):
            rest = z[len(b"echo '~>:'"):]
            ziel, _, rest = rest.partition(b";tee /dev/null <")
            quelle, _, _ = rest.partition(b";echo '~>'")
            inhalt = self.dateien.get(quelle.decode("latin-1").strip(), b"")
            daten = b"~>:" + ziel.strip() + b"\r\n" + inhalt.replace(b"\n", b"\r\n") + b"~>\r\n"
            if self.g is None:
                self.l.sende(daten)
            else:                               # a peer with RTS/CTS flow control reacts within about two characters
                self.l.sende_gebremst(self.g, 0, daten, stueck=2, zyklen=5_120, max_zyklen=12_000_000_000)
        self.l.sende(b"$ ")
