#!/usr/bin/env python3
"""Plan 65 L2/L3: guest run over CP/A with the serial lines of the emulator (Telnet server on the lines X6 = tty1 and X5 = tty2).

The debugger k1520dbg of the emulator project has no serial transports; they exist in the C API of the core (`k1520_serial_*`, Python binding
`app.core_binding.k1520.K1520Emulator`).  This module therefore drives the machine from Python instead of a debugger script: same machine as
tools/plus/cpa_lauf.py (A5120.16 + EM256, Lade-ROM ul4, GIDE-CP/A, 4 x K5601), same disks (cpa_disk.bootdiskette, cpa_lauf._disks), same boot sequence
(`M8KBOOT`, mask `ready (r)`, `r`), but keys are typed through the binding and the lines of the SIO A33 are connected to host sockets.

  g = Gast(arbeit, kernel_bytes, dateien={"name": bytes}, taktquelle_tty2=1)
  g.boot()                                  boots up to `login:`
  g.tippe("root\\r"); g.warte("#")           type on the console / wait for a text on the console screen
  l2 = g.leitung(1)                         Telnet client of the line X5 (index 1: tty2); l1 = g.leitung(0): X6 (tty1)
  l2.sende(b"abc\\r"); g.laufe(2_000_000); l2.puffer   run the machine, read what the guest sent on the line

Needs the emulator project (tools/emu.py, env K1520EMU) with the built core library; module functions raise `Fehlt` otherwise.  No change to the emulator.
"""
import os
import select
import shutil
import socket
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import cpa  # noqa: E402
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402

Fehlt = cpa_disk.Fehlt
ENTER = 0x01000004
IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
DISKFORMAT = "ss80_26x128"            # name only has to fit the K5601 drive; for .hfe the geometry comes from the file


def binding():
    """-> module app.core_binding.k1520 of the emulator project (raises Fehlt)."""
    if emu.fehlt():
        raise Fehlt("emulator project")
    pfad = emu.emulator()
    if pfad not in sys.path:
        sys.path.insert(0, pfad)
    try:
        from app.core_binding import k1520
    except Exception as e:        # noqa: BLE001  library not built / not importable
        raise Fehlt("python binding of the emulator core: %s" % e)
    return k1520


class Leitung:
    """Telnet client on one serial line of the emulator (server role there).  Strips Telnet commands, keeps everything received in `puffer`."""

    def __init__(self, port, binaer=False):
        self.binaer = binaer          # answer the BINARY / SGA offers of the emulator: then a NUL is data and a CR is not padded (RFC 856)
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.sock.setblocking(False)
        self.puffer = bytearray()
        self.roh = bytearray()
        self._rest = b""

    def lies(self):
        """Take what has arrived (non-blocking)."""
        while True:
            try:
                r, _, _ = select.select([self.sock], [], [], 0)
                if not r:
                    return
                d = self.sock.recv(4096)
            except OSError:
                return
            if not d:
                return
            self.roh += d
            self._telnet(d)

    def _telnet(self, d):
        d = self._rest + d
        self._rest = b""
        i = 0
        while i < len(d):
            b = d[i]
            if b != IAC:
                self.puffer.append(b)
                i += 1
            elif i + 1 >= len(d):
                self._rest = d[i:]
                return
            elif d[i + 1] == IAC:
                self.puffer.append(IAC)
                i += 2
            elif d[i + 1] in (DO, DONT, WILL, WONT):
                if i + 2 >= len(d):
                    self._rest = d[i:]
                    return
                if self.binaer and d[i + 2] in (0, 3):                  # BINARY, SUPPRESS-GO-AHEAD: agree
                    antwort = {WILL: DO, DO: WILL}.get(d[i + 1])
                    if antwort is not None:
                        self.sock.setblocking(True)
                        self.sock.sendall(bytes([IAC, antwort, d[i + 2]]))
                        self.sock.setblocking(False)
                i += 3          # other options are not answered (the emulator needs no negotiation, checked in the run)
            elif d[i + 1] == SB:
                j = d.find(bytes([IAC, SE]), i)
                if j < 0:
                    self._rest = d[i:]
                    return
                i = j + 2
            else:
                i += 2

    def sende(self, daten):
        """Send bytes to the guest (IAC doubled)."""
        self.sock.setblocking(True)
        self.sock.sendall(bytes(daten).replace(bytes([IAC]), bytes([IAC, IAC])))
        self.sock.setblocking(False)

    def sende_gebremst(self, g, i, daten, stueck=8, zyklen=19_000, rts=True, max_zyklen=4_000_000_000):
        """Send `daten` the way a peer with RTS/CTS flow control does: a piece of `stueck` bytes every `zyklen` machine cycles (~ line speed at 9600 baud: 8 bytes
        per 20 480 cycles), and only while the guest holds RTS (emulator serial status of line i; `rts=False` ignores it).  Returns (cycles used, number of pieces
        that had to wait for RTS)."""
        pos = 0
        warte = 0
        z = 0
        while pos < len(daten):
            if rts and not g.e.serial_status(i).rts:
                warte += 1
            else:
                self.sende(daten[pos:pos + stueck])
                pos += stueck
            g.laufe(zyklen, chunk=zyklen)
            z += zyklen
            if z > max_zyklen:
                raise TimeoutError("sent %d of %d bytes" % (pos, len(daten)))
        return z, warte

    def zu(self):
        try:
            self.sock.close()
        except OSError:
            pass


class Gast:
    def __init__(self, arbeit, kernel, dateien=None, taktquelle_tty2=1, taktquelle_tty1=1, io_quelle=None, com=None, em="em256", wurzel=None, drucker=False, usr=None):
        self.k = binding()
        self.arbeit = os.path.abspath(arbeit)
        os.makedirs(self.arbeit, exist_ok=True)
        self.kernel = kernel if isinstance(kernel, (bytes, bytearray)) else open(kernel, "rb").read()
        self.dateien = dict(dateien or {})
        for n in range(1, 100):                      # marker files of `kommando`: `cat eNN` prints ENDENN
            self.dateien.setdefault("e%02d" % n, ("ENDE%02d\n" % n).encode())
        self.nr = 0
        self.taktquelle_tty2, self.taktquelle_tty1 = taktquelle_tty2, taktquelle_tty1
        self.io_quelle, self.com, self.em = io_quelle, com, em
        self.drucker = drucker                       # also connect the printer line (index 2, SIO A32 B) to a Telnet server
        self.wurzel = wurzel                         # root disk image to use instead of the one of the emulator project (e.g. with /dev/tty2)
        self.usr = usr                               # disk image for drive B (mounted on /usr) instead of the usr disk of the emulator project
        self.leitungen = []
        self.e = None

    # ---- machine ----------------------------------------------------------------------------------------------
    def _bauen(self):
        a = self.arbeit
        boot = cpa_disk.bootdiskette(a, kernel=self.kernel, io_quelle=self.io_quelle, com=self.com)
        cpa_lauf._disks(a, [self.dateien], [], [n for n in self.dateien if not n.endswith((".c", ".h", ".s", ".txt"))])
        platte = os.path.join(a, "platte.img.gz")
        shutil.copyfile(cpa.GIDE_PLATTE, platte)
        self.pfade = {"boot": boot, "A": os.path.join(a, "tmp.hfe"), "B": os.path.join(a, "usr.hfe"), "C": os.path.join(a, "root.hfe"),
                      "D": os.path.join(a, "d0.hfe")}
        if self.wurzel:
            shutil.copyfile(self.wurzel, self.pfade["C"])
        if self.usr:
            shutil.copyfile(self.usr, self.pfade["B"])
        self.platte = platte

    def boot(self):
        """Boot over CP/A and M8KBOOT up to `login:`; the lines are configured and started before the kernel runs."""
        self._bauen()
        k = self.k
        e = k.K1520Emulator(machine="a5120", gide={"basis": 0xD0}, drive_types=["K5601"] * 4, konfig={"laderom": "ul4", "em": self.em})
        self.e = e
        if not e.gide_image_mount(self.platte):
            raise RuntimeError("GIDE image: %s" % e.gide_error())
        if not e.mount_disk(0, self.pfade["boot"], DISKFORMAT):
            raise RuntimeError("boot disk: %s" % e.last_error())
        # serial lines: Telnet server on a free port each (V.24 X6 = index 0, IFSS X5 = index 1)
        self.ports = {}
        for i in ((0, 1, 2) if self.drucker else (0, 1)):
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            felder = dict(betriebsart=k.SER_TELNET, rolle=k.SER_SERVER, port=port, loop=False)
            if i < 2:
                felder["taktquelle"] = self.taktquelle_tty2 if i == 1 else self.taktquelle_tty1      # 1 = CTC A34 (K2 with W1:7 moved / K1 with X8-X9): the baud of mutoscpa counts
            if not e.serial_configure(i, **felder) or not e.serial_start(i):
                raise RuntimeError("serial line %d not started" % i)
            self.ports[i] = e.serial_status(i).port_aktiv if hasattr(e.serial_status(i), "port_aktiv") else port
        e.power_on()
        self.warte("A>", 600_000_000)
        self.tippe("M8KBOOT\r")
        self.warte("ready (r)", 600_000_000)
        for lw, name in enumerate("ABCD"):
            e.unmount_disk(lw)
            if not e.mount_disk(lw, self.pfade[name], DISKFORMAT):
                raise RuntimeError("disk %s: %s" % (name, e.last_error()))
        self.tippe("r")
        self.warte("login:", 1_200_000_000)

    # ---- running and typing -----------------------------------------------------------------------------------
    def laufe(self, zyklen, chunk=400_000):
        """Run `zyklen` machine cycles in pieces; the host sockets are served in between."""
        fertig = 0
        while fertig < zyklen:
            fertig += self.e.run(min(chunk, zyklen - fertig))
            for l in self.leitungen:
                l.lies()
            time.sleep(0.0005)

    def bild(self):
        return self.e.screen_text()

    def warte(self, text, max_zyklen, chunk=400_000):
        """Run until `text` stands on the console screen; raises TimeoutError with the screen text."""
        fertig = 0
        while fertig < max_zyklen:
            fertig += self.e.run(chunk)
            for l in self.leitungen:
                l.lies()
            if text in self.e.screen_text():
                return True
            time.sleep(0.0005)
        raise TimeoutError("%r not on the screen:\n%s" % (text, self.e.screen_text()))

    def tippe(self, text, pause=300_000):
        for ch in text:
            code = ENTER if ch == "\r" else ord(ch)
            umsch = ch.isupper() or ch in '!"#$%&()*+:<>?_^|{}~'
            self.e.key_press(code, umsch, False)
            self.laufe(pause)
            self.e.key_release(code)
            self.laufe(pause)

    def warte_bis(self, bedingung, max_zyklen, chunk=400_000, was="condition"):
        """Run until bedingung() is true (it may look at the line buffers)."""
        fertig = 0
        while fertig < max_zyklen:
            fertig += self.e.run(chunk)
            for l in self.leitungen:
                l.lies()
            if bedingung():
                return True
            time.sleep(0.0005)
        raise TimeoutError("%s not reached\n%s" % (was, self.e.screen_text()))

    def kommando(self, text, max_zyklen=2_000_000_000):
        """Type `text;cat eNN` and wait for the marker ENDENN on the console (a unique marker per call; there is no echo command on the disks)."""
        self.nr += 1
        marke = "ENDE%02d" % self.nr
        self.tippe("%s;cat e%02d\r" % (text, self.nr))
        self.warte(marke, max_zyklen)

    def anmelden(self):
        """Single-user login as root on the console and the three mounts of the work disks (rk1 /usr, rk3 /mnt = the disk with `dateien`, rk0 /tmp)."""
        self.tippe("root\r")
        self.laufe(100_000_000)
        self.tippe("/etc/mount /dev/rk1 /usr;/etc/mount /dev/rk3 /mnt;/etc/mount /dev/rk0 /tmp;cd /mnt;PATH=/bin:/usr/bin:/mnt\r")
        self.laufe(150_000_000)

    def leitung(self, i, binaer=False):
        l = Leitung(self.ports[i], binaer)
        self.leitungen.append(l)
        return l

    def ende(self):
        for l in self.leitungen:
            l.zu()
        if self.e is not None:
            for i in (0, 1, 2):
                self.e.serial_stop(i)
            del self.e
            self.e = None
