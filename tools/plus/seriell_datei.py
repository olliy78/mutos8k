"""Plan 65 L4 step 3: a 64 KB file with all 256 byte values over tty1 (X6), 8 bits, raw mode, in both directions, bit-identical; throughput.

Guest to host: `cat /mnt/daten` into the raw tty.  Host to guest: the host sends the file like a peer with RTS/CTS (a piece every ~line time, only while the
guest holds RTS), `dd bs=1 count=N` writes it to /tmp, `cmp` compares it with the original on the guest.  The guest side of tty1 needs 8N1 (+ RTS/CTS): the patch block
of the M8KBOOT.COM handed in (`com`) has WR3/WR4/WR5 of tty1 in bytes 44..46.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
for d in ('tools/plus', 'tools', 'tools/disks'):
    sys.path.insert(0, os.path.join(ROOT, d))
import emu  # noqa: E402
import seriell_burst as SB  # noqa: E402
import seriell_lauf as S  # noqa: E402
import wurzel_tty2 as W  # noqa: E402

LAENGE = 65536


def muster(n=LAENGE):
    """All 256 byte values, several times, in a changing order (so that a shift or a lost byte shows)."""
    b = bytearray()
    i = 0
    while len(b) < n:
        b += bytes(((j * 167 + 13 * i) & 0xFF) for j in range(256))     # 167 is odd: every block is a permutation of 0..255
        i += 1
    return bytes(b[:n])


def com_8n1(com, rtscts=True):
    """M8KBOOT.COM with tty1 set to 8N1 (+ RTS/CTS) in the patch block (bytes 44..46 = WR3, WR4, WR5; checksum fixed)."""
    i = com.find(b"M8KCFG")
    assert i >= 0 and com.count(b"M8KCFG") == 1
    b = bytearray(com)
    b[i + 44:i + 47] = bytes([0xE1, 0x44, 0xEA]) if rtscts else bytes([0xC1, 0x44, 0x68])
    b[i + 127] = (-sum(b[i:i + 127])) % 256
    return bytes(b)


def uebertragen(arbeit, kernel, com, rts=True, io_quelle=None, laenge=LAENGE, phasen=("tx", "rx")):
    """-> dict(tx_ok, rx_ok, tx_zyklen, rx_zyklen, rts_wartet, tx_bytes (host received), cmp_text)"""
    daten = muster(laenge)
    os.makedirs(arbeit, exist_ok=True)
    wurzel = None if os.environ.get("SERSTOCK") else W.patch(emu.mutos_disk("a5120_mutos8000_root_mfm.hfe"), os.path.join(arbeit, "root.hfe"))
    raw = b"/bin/stty raw -echo -crmod tabs width 0 length 0"
    VIERTEL = laenge // 4          # dd takes a count of at most 32767: four dd runs of a quarter each
    dateien = {"x": b"x\n", "dd": SB.dd_bytes(), "daten": daten, "ok": b"IDENTICAL\n"}
    dateien["r.sh"] = (raw.decode() + "\n/bin/cat /mnt/ok\n" + "".join("/mnt/dd of=/tmp/r%d bs=1 count=%d\n" % (k, VIERTEL) for k in range(1, 5)) + "/bin/stty -raw echo crmod\n").encode()   # a script: a command line this long would hit the 256-character limit of the tty line
    dateien["c.sh"] = ("".join("/mnt/cmp /mnt/d%d /tmp/r%d\n/bin/ls -l /tmp/r%d\n" % (k, k, k) for k in range(1, 5)) + "/bin/cat /mnt/ok\n").encode()
    for k in range(4):
        dateien["d%d" % (k + 1)] = daten[k * VIERTEL:(k + 1) * VIERTEL]
    for name in ("cmp", "od"):
        t = SB.tempfile.mkdtemp(prefix="cmdget_")
        SB.subprocess.run(emu.tool_cmd("k1520disktool") + ["get", emu.mutos_disk("a5120_mutos8000_cmd_mfm.hfe"), "bin/" + name, "--to", t], check=True, stdout=SB.subprocess.DEVNULL)
        dateien[name] = open(os.path.join(t, "bin", name), "rb").read()
    g = S.Gast(os.path.join(arbeit, "g"), kernel, dateien, wurzel=wurzel, io_quelle=io_quelle, com=com)
    erg = {}
    try:
        g.boot()
        l1 = g.leitung(0, binaer=True)          # Telnet BINARY: NUL bytes and bare CR are data
        g.leitung(1)
        g.anmelden()
        g.e.key_press(ord("z"), False, True)
        g.laufe(300_000)
        g.e.key_release(ord("z"))
        g.laufe(300_000)
        g.warte_bis(lambda: b"login: " in bytes(b & 0x7F for b in l1.puffer), 3_000_000_000)       # getty writes with even parity: bit 7 is data on an 8-bit line
        l1.puffer.clear()
        l1.sende(b"root\r")
        g.warte_bis(lambda: b"# " in bytes(b & 0x7F for b in l1.puffer), 3_000_000_000)

        def tippe(text, pause=500_000):
            for i in range(0, len(text), 12):
                l1.sende(text[i:i + 12])
                g.laufe(pause)

        if "tx" in phasen:
            # --- guest -> host
            l1.puffer.clear()
            basis_tx = g.e.serial_status(0).bytes_gesendet          # what the emulator took from the guest SIO so far
            tippe(raw + b";/bin/cat /mnt/daten;/bin/stty -raw echo crmod\r")
            g.warte_bis(lambda: bytes(l1.puffer).count(daten[:32]) >= 1, 3_000_000_000, was="start of the data from the guest")
            i0 = bytes(l1.puffer).find(daten[:32])
            c = 0
            while len(l1.puffer) - i0 < laenge and c < 6_000_000_000:
                c += g.e.run(400_000)
                for x in g.leitungen:
                    x.lies()
            erg["tx_zyklen"] = c
            g.laufe(200_000_000)
            st = g.e.serial_status(0)
            erg["emu_gesendet"] = st.bytes_gesendet - basis_tx          # bytes the guest SIO sent (emulator count) since the command
            erg["host_empfangen"] = len(l1.puffer)
            erg["tx_fehler"] = g.e.mem_read(SB._marken()["V_TXERR"])     # mutoscpa: transmit requests ended with "Tx buffer not empty"
            buf = bytes(l1.puffer)
            i = buf.find(daten[:32])
            erg["tx_ok"] = i >= 0 and buf[i:i + laenge] == daten
            if i >= 0 and not erg["tx_ok"]:
                x = buf[i:]
                k = next((k for k in range(min(len(x), laenge)) if x[k] != daten[k]), None)
                erg["tx_erste_abweichung"] = k
                if k is not None:                       # length of the gap: the smallest g with x[k:] == daten[k+g:]
                    erg["tx_luecke"] = next((g_ for g_ in range(1, 600) if x[k:k + 64] == daten[k + g_:k + g_ + 64]), None)
            open(os.path.join(arbeit, "tx.bin"), "wb").write(buf)
            erg["tx_bytes"] = len(buf) - i if i >= 0 else 0
            g.laufe(400_000_000)
        if "rx" in phasen:
            # --- host -> guest: raw mode without echo (an echo of a full-speed stream is not lossless: the kernel drops echo when its output queue is full),
            # dd writes the bytes into a file on the guest, `cmp` compares it with the original on the guest
            l1.puffer.clear()
            tippe(b"/bin/sh /mnt/r.sh\r")
            # the marker is printed after `stty raw` and before dd starts: the host must not send before the line is raw (it is cooked and echoing until then)
            g.warte_bis(lambda: b"IDENTICAL" in bytes(l1.puffer), 6_000_000_000, was="raw mode and marker")
            g.laufe(150_000_000)
            l1.puffer.clear()
            # Telnet NVT: a bare CR goes out as CR NUL (the emulator strips the NUL again)
            def stall_dump():
                if not os.environ.get("SERDUMP"):
                    return
                m = SB._marken()
                rd = g.e.mem_read
                print("PUFFER", len(l1.puffer), bytes(l1.puffer)[-300:], flush=True)
                for n, k in (("RHDR1", 4), ("DCB7", 24), ("KLASSEN", 20), ("V_VERLUST", 1), ("V_HS1", 2)):
                    print("DUMP", n, "%04X" % m[n], bytes(rd(m[n] + i) for i in range(k)).hex(), flush=True)
                print("RTS", g.e.serial_status(0).rts, "Z80 pc %04X" % g.e.debug_cpu(0)[0], "bytes_empf", g.e.serial_status(0).bytes_empfangen, "puf", g.e.serial_status(0).puffer_empfangen, flush=True)
                g.tippe("root\r")
                g.laufe(600_000_000)
                g.tippe("/mnt/dd if=/dev/kmem bs=2 skip=20538 count=30|/mnt/od -x\r")
                g.laufe(1_800_000_000)
                g.tippe("/mnt/dd if=/dev/kmem bs=2 skip=20598 count=14|/mnt/od -x\r")
                g.laufe(1_800_000_000)
                print("CONS", g.bild(), flush=True)
            try:
                z, warte = l1.sende_gebremst(g, 0, daten, stueck=2, zyklen=5_120, rts=rts, max_zyklen=12_000_000_000)      # a peer reacts to RTS within about two characters
                erg["rx_zyklen"], erg["rts_wartet"] = z, warte
                g.warte_bis(lambda: bytes(l1.puffer).count(b"records out") >= 4, (900_000_000 if os.environ.get("SERDUMP") else 4_000_000_000), was="end of dd")
            except TimeoutError:
                stall_dump()
                raise
            g.laufe(200_000_000)
            l1.puffer.clear()
            tippe(b"/bin/sh /mnt/c.sh\r")
            try:
                g.warte_bis(lambda: b"IDENTICAL" in bytes(l1.puffer), 3_000_000_000, was="cmp result")
            except TimeoutError:
                pass
            erg["cmp_text"] = bytes(l1.puffer).decode("latin-1")
            erg["rx_ok"] = "IDENTICAL" in erg["cmp_text"] and "differ" not in erg["cmp_text"] and "EOF" not in erg["cmp_text"]
    finally:
        g.ende()
    return erg


if __name__ == "__main__":
    import json
    com = com_8n1(open(pfade.ort("mutos_io/cpa/m8kboot.com"), "rb").read(), "--ohne-rts" not in sys.argv)
    out = uebertragen(sys.argv[1], open(os.environ["K1520_PLUS_KERNEL"], "rb").read(), com, rts=("--ohne-rts" not in sys.argv), phasen=("tx",) if "--nur-tx" in sys.argv else (("rx",) if "--nur-rx" in sys.argv else ("tx", "rx")))
    print(json.dumps({k: v for k, v in out.items() if k != "tx_bytes"}))
