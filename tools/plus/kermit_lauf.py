#!/usr/bin/env python3
"""Plan 65 L5: guest runs of G-Kermit (mutos-plus/userspace/ergaenzung/gkermit) over the serial lines of the emulator.

The partner is G-Kermit itself, built on the host from the UNCHANGED sources (the archive work/gkermit/lade/gku201.tar.gz if it is
there, else the checked-in folder, which without -DMUTOS behaves like the original) and run on a pseudo terminal that is relayed to
the Telnet line of the emulator (BINARY).  The guest side is used as a user would: login on the line through getty, then `gkermit`.

  host_bauen(ordner) -> (program, "archive" | "folder")
  usr_platte(ziel, dateien)      disk for /usr: /usr/bin/gkermit and the files of the test in /usr/tmp
  Sitzung(gast, i)               shell on line i (0 = tty1, 1 = tty2): an(), kommando(), start(), host(), warte_ende()
  Stoerung(kippen, streichen)    faults on one direction: flip a bit / drop bytes at given stream offsets

Root disk, line setup and the way to take the disks apart come from tools/plus/uucp_lauf.py.
"""
import fcntl
import hashlib
import os
import pty
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tty

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import uucp_lauf as U  # noqa: E402  (sets up the other tool paths)
import erg  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HIER))
ARCHIV = os.path.join(REPO, "work", "gkermit", "lade", "gku201.tar.gz")
ARCHIV_SHA = "19f9ac00d7b230d0a841928a25676269363c2925afc23e62704cde516fc1abbd"
QUELLEN = ("gkermit.c", "gcmdline.c", "gunixio.c", "gproto.c", "gkermit.h")
TAKT = 2457600                  # machine cycles per second


def host_bauen(ordner):
    """gcc build of the unchanged G-Kermit in `ordner` -> (path of the program, where the sources came from)."""
    os.makedirs(ordner, exist_ok=True)
    quelle = os.path.join(ordner, "q")
    os.makedirs(quelle, exist_ok=True)
    herkunft = "folder"
    if os.path.isfile(ARCHIV):
        with open(ARCHIV, "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest() == ARCHIV_SHA, ARCHIV
        with tarfile.open(ARCHIV) as t:
            for m in t.getmembers():
                n = os.path.basename(m.name)
                if m.isfile() and n in QUELLEN:
                    with open(os.path.join(quelle, n), "wb") as f:
                        f.write(t.extractfile(m).read())
        herkunft = "archive"
    else:
        for n in QUELLEN:
            shutil.copyfile(erg.pfad("gkermit", n), os.path.join(quelle, n))
    prog = os.path.join(ordner, "gkermit")
    subprocess.run(["gcc", "-std=gnu89", "-w", "-O", "-DPOSIX", "-o", prog] + [os.path.join(quelle, n) for n in QUELLEN if n.endswith(".c")],
                   check=True)
    return prog, herkunft


def usr_platte(ziel, dateien):
    """A disk for /usr with gkermit and the files {name: bytes} in /usr/tmp."""
    with open(erg.bereitstellen("gkermit"), "rb") as f:
        d = {"bin/gkermit": (f.read(), 0o755)}
    for n, b in dateien.items():
        d["tmp/" + n] = (b, 0o666)
    with tempfile.TemporaryDirectory(prefix="kermit_usr_") as tmp:
        U._baum(tmp, {"bin": 0o755, "tmp": 0o777}, d)
        U.gastlauf._create(ziel, 120)
        rc, o = U.gast_as._lauf([U.gast_as.disktool(), "put", ziel, tmp])
        if rc:
            raise RuntimeError("put: " + o)
    U.W.disktool("check", ziel, "--full")
    return ziel


class Stoerung:
    """Faults on one direction of the line: `kippen` = stream offsets whose bit 2 is flipped, `streichen` = {offset: number of bytes lost}."""

    def __init__(self, kippen=(), streichen=None):
        self.kippen = set(kippen)
        self.streichen = dict(streichen or {})
        self.pos = 0
        self.fehlt = 0
        self.gekippt = 0
        self.gestrichen = 0

    def __call__(self, daten):
        r = bytearray()
        for b in daten:
            if self.pos in self.streichen:
                self.fehlt = self.streichen[self.pos]
            if self.fehlt:
                self.fehlt -= 1
                self.gestrichen += 1
            elif self.pos in self.kippen:
                r.append(b ^ 4)
                self.gekippt += 1
            else:
                r.append(b)
            self.pos += 1
        return bytes(r)


class Host:
    """The host gkermit on a pseudo terminal."""

    def __init__(self, prog, args, cwd):
        self.master, slave = pty.openpty()
        tty.setraw(slave)
        env = {k: v for k, v in os.environ.items() if k != "GKERMIT"}
        self.fehler = open(os.path.join(cwd, "host.err"), "ab")
        self.p = subprocess.Popen([prog] + list(args), stdin=slave, stdout=slave, stderr=self.fehler, cwd=cwd, env=env)
        os.close(slave)
        fcntl.fcntl(self.master, fcntl.F_SETFL, os.O_NONBLOCK)
        self.offen = bytearray()        # line bytes not yet taken by the pty

    def nimm(self):
        r = bytearray()
        while True:
            try:
                d = os.read(self.master, 4096)
            except OSError:
                break
            if not d:
                break
            r += d
        return bytes(r)

    def gib(self, daten):
        self.offen += daten
        while self.offen:
            try:
                n = os.write(self.master, self.offen)
            except OSError:
                return
            del self.offen[:n]

    def ende(self):
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait()
        os.close(self.master)
        self.fehler.close()


class Sitzung:
    """A login shell of the guest on line `i`; the host end relays to a Host gkermit while one is set."""

    def __init__(self, gast, i):
        self.g = gast
        self.l = gast.leitung(i, binaer=True)
        self.text = bytearray()         # everything from the guest, 8 bit
        self.host = None
        self.nach_guest = Stoerung()    # host -> guest
        self.vom_guest = Stoerung()     # guest -> host
        self.takt = 0
        self.nr = 0
        self.gesendet = bytearray()     # bytes of the guest since the host gkermit was started

    def pumpe(self):
        self.l.lies()
        if self.l.puffer:
            d = bytes(self.l.puffer)
            self.l.puffer.clear()
            self.text += d
            if self.host is not None:
                self.gesendet += d
                self.host.gib(self.vom_guest(d))
        if self.host is not None:
            self.host.gib(b"")
            d = self.host.nimm()
            if d:
                self.l.sende(self.nach_guest(d))

    def laufe(self, zyklen, chunk=50_000):
        fertig = 0
        while fertig < zyklen:
            self.g.laufe(chunk, chunk=chunk)
            fertig += chunk
            self.takt += chunk
            self.pumpe()

    def warte(self, was, ab=0, max_zyklen=3_000_000_000):
        """Until the 7 bit text of the guest contains `was` (searched from offset `ab`)."""
        fertig = 0
        while fertig < max_zyklen:
            self.laufe(500_000)
            fertig += 500_000
            if was in self.sieben(ab):
                return
        raise TimeoutError("%r not received: %r\nhost: %s" % (was, self.sieben(ab)[-600:], self.host and self.host.p.poll()))

    def sieben(self, ab=0):
        return bytes(b & 0x7F for b in self.text[ab:])

    def tippe(self, s):
        for c in s:                     # character by character, the echo runs in between
            self.l.sende(c.encode())
            self.laufe(50_000)

    def an(self):
        self.warte(b"login: ")
        ab = len(self.text)
        self.tippe("root\r")
        self.warte(b"# ", ab)

    def kommando(self, text):
        """Run `text` in the shell -> its output (7 bit)."""
        self.nr += 1
        marke = "EN%02d" % self.nr
        ab = len(self.text)
        self.tippe('%s;echo E""N%02d\r' % (text, self.nr))
        self.warte(marke.encode(), ab)
        self.warte(b"# ", ab + self.sieben(ab).index(marke.encode()))
        aus = self.sieben(ab)
        aus = aus[aus.index(b"\n") + 1:aus.index(marke.encode())]
        return aus.replace(b"\r", b"")

    def uebertrage(self, gastbefehl, prog, hostargs, cwd, bereit, stoerung_hin=None, stoerung_her=None, max_zyklen=3_000_000_000,
                   abbrechen=None):
        """Type `gastbefehl`, start the host gkermit when `bereit` appears, relay until the shell reports the status.
        abbrechen: kill the host gkermit after that many bytes went over the line (both directions).  -> (status, cycles)"""
        self.nr += 1
        marke = "ST%02d=" % self.nr
        ab = len(self.text)
        self.nach_guest = stoerung_hin or Stoerung()
        self.vom_guest = stoerung_her or Stoerung()
        self.tippe('%s;echo S""T%02d=$?\r' % (gastbefehl, self.nr))
        self.warte(bereit, ab)
        start = self.takt
        # no timeout on the host (-b 0): the emulator does not run in real time; the guest's timeout drives every repetition
        self.host = Host(prog, ["-b", "0"] + list(hostargs), cwd)
        rest = self.text[ab:]
        k = rest.find(b"\x01")          # an S packet that came before the host process was started
        self.gesendet = bytearray()
        if k >= 0:
            self.gesendet += rest[k:]
            self.host.gib(bytes(rest[k:]))
        try:
            fertig = 0
            while True:
                self.laufe(500_000)
                fertig += 500_000
                if abbrechen is not None and self.host is not None and self.nach_guest.pos + self.vom_guest.pos >= abbrechen:
                    self.host.ende()
                    self.host = None
                    abbrechen = None
                t = self.sieben(ab)
                k = t.find(marke.encode())
                if k >= 0 and b"# " in t[k:]:
                    break
                if fertig > max_zyklen:
                    raise TimeoutError("%s: no end: %r host %s" % (gastbefehl, t[-600:], self.host and self.host.p.poll()))
            zyklen = self.takt - start
            self.host_rc = None
            if self.host is not None:
                try:
                    self.host_rc = self.host.p.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if self.host is not None:
                self.host.ende()
                self.host = None
        return int(t[k + len(marke):].split()[0]), zyklen
