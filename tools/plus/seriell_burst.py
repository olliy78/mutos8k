"""Plan 65 L4: measure the receive path mutoscpa -> kernel on tty1 (X6) / tty2 (X5).

For every burst size the host sends the bytes at full line speed (9600 baud) into a line whose tty is in raw mode without echo (`stty raw -echo length 0`)
while `dd bs=1 count=N` reads it.  The harness samples the receive ring of mutoscpa every 10 000 machine cycles (write and read pointer) and V_VERLUST:
pushed = characters the ISR put into the ring, popped = characters the main loop gave to the kernel (one vector interrupt each), dropped = ring full.
Machine clock 2.4576 MHz: 2560 cycles per character at 9600 baud 7O1 (960 characters/s).  Works with the old ring (QUEUE_TTYn, 40 slots,
8-bit indices) and the new one (RHDRn / RINGn, 512 slots, 16-bit pointers): the marks of the M80 listing tell which.

  python3 -I tools/plus/seriell_burst.py DIR 40,64,128,200,448 0,1      (K1520_PLUS_KERNEL, K1520EMU set)
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import importlib.util as U
import json
import os
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
for d in ('tools/plus', 'tools', 'tools/disks'):
    sys.path.insert(0, os.path.join(ROOT, d))
import emu  # noqa: E402
import seriell_lauf as S  # noqa: E402
import wurzel_tty2 as W  # noqa: E402


def _marken(quelle=None):
    sp = U.spec_from_file_location('cpab', pfade.ort('mutos_io/cpa/build.py'))
    B = U.module_from_spec(sp)
    sp.loader.exec_module(B)
    return B.marken(quelle)


def dd_bytes():
    t = tempfile.mkdtemp(prefix="ddget_")
    subprocess.run(emu.tool_cmd("k1520disktool") + ["get", emu.mutos_disk("a5120_mutos8000_cmd_mfm.hfe"), "bin/dd", "--to", t], check=True, stdout=subprocess.DEVNULL)
    return open(os.path.join(t, "bin", "dd"), "rb").read()


def messen(arbeit, kernel, groessen, leitungen, io_quelle=None, com=None, melde=None, leser="dd"):
    """-> list of dicts per (line, size): pushed, popped, dropped, dd_done, max_ring, first_push, last_push, last_pop."""
    os.makedirs(arbeit, exist_ok=True)
    wurzel = W.patch(emu.mutos_disk("a5120_mutos8000_root_mfm.hfe"), os.path.join(arbeit, "root.hfe"))
    m = _marken(io_quelle)
    neu = "RHDR1" in m
    g = S.Gast(os.path.join(arbeit, "g"), kernel, {"x": b"x\n", "dd": dd_bytes()}, wurzel=wurzel, io_quelle=io_quelle, com=com)
    res = []
    try:
        g.boot()
        ls = [g.leitung(0), g.leitung(1)]
        g.anmelden()
        g.e.key_press(ord("z"), False, True)
        g.laufe(300_000)
        g.e.key_release(ord("z"))
        g.laufe(300_000)
        g.warte_bis(lambda: all(b"login: " in bytes(l.puffer) for l in ls), 3_000_000_000)
        for l in ls:
            l.puffer.clear()
            l.sende(b"root\r")
        g.warte_bis(lambda: all(b"# " in bytes(l.puffer) for l in ls), 3_000_000_000)
        rd = g.e.mem_read
        for li in leitungen:
            l = ls[li]
            vv = m["V_VERLUST"]
            if neu:
                hdr = m["RHDR%d" % (li + 1)]
                base = m["RING%d" % (li + 1)]
                modul = 512

                def zeiger():
                    return ((rd(hdr) + 256 * rd(hdr + 1) - base), (rd(hdr + 2) + 256 * rd(hdr + 3) - base))
            else:
                qa = m["QUEUE_TTY%d" % (li + 1)]
                modul = 40

                def zeiger():
                    return (rd(qa) - 4, rd(qa + 1) - 4)
            for n in groessen:
                l.puffer.clear()
                if leser == "sleep":                            # nobody reads: pure interrupt and ttyinput cost (one burst per boot, the shell stays blocked)
                    cmd = b"/bin/stty raw -echo length 0;/bin/cat >/dev/null\r"
                else:
                    cmd = ("/bin/stty raw -echo length 0;/mnt/dd of=/tmp/rx%d bs=1 count=%d\r" % (li, n)).encode()
                for i in range(0, len(cmd), 12):                # a long line typed at once would overflow the old ring itself
                    l.sende(cmd[i:i + 12])
                    g.laufe(500_000)
                g.laufe(150_000_000)
                v0 = rd(vv)
                pw, pr = zeiger()
                pushes = pops = cyc = 0
                samples = []
                burst = bytes((i * 7 + 33) % 94 + 33 for i in range(n))     # printable, no CR/LF/XON/XOFF
                l.sende(burst)
                while cyc < 12_000_000:
                    cyc += g.e.run(10_000)
                    for x in g.leitungen:
                        x.lies()
                    w, r = zeiger()
                    if (w - pw) % modul > 8 or (r - pr) % modul > 70:       # torn read: the run stopped between the two bytes of a pointer store
                        g.e.run(40)
                        w, r = zeiger()
                    pushes += (w - pw) % modul
                    pops += (r - pr) % modul
                    pw, pr = w, r
                    samples.append((cyc, pushes, pops, (w - r) % modul))
                loss = (rd(vv) - v0) & 0xFF
                g.laufe(400_000_000)
                done = b"records" in bytes(l.puffer)
                tp = next((c for c, p, o, _ in samples if p >= pushes), None)
                to = next((c for c, p, o, _ in samples if o >= pops), None)
                tp0 = next((c for c, p, o, _ in samples if p >= 1), None)
                r = dict(line=li, n=n, pushed=pushes, popped=pops, dropped=loss, dd_done=done, max_ring=max(s[3] for s in samples),
                         first_push=tp0, last_push=tp, last_pop=to)
                res.append(r)
                if melde:
                    melde(r)
                if leser == "sleep":
                    break
                if not done:                                    # let dd finish: send what was lost
                    l.sende(b"z" * max(n - pushes, 1))
                    g.laufe(400_000_000)
                l.sende(b"/bin/stty -raw echo\n")
                g.laufe(300_000_000)
                l.sende(b"\r")
                g.laufe(200_000_000)
    finally:
        g.ende()
    return res


def echo_pruefen(arbeit, kernel, daten, leitungen, io_quelle=None, com=None, raw=True):
    """Raw mode with echo: every byte the line receives comes back through the kernel.  Send `daten` in one burst per line and return, per line,
    (echo == daten, received echo).  Proves order and integrity of the receive path (and the transmit path of the echo) for the given bytes.
    `daten` must not contain CR/LF/TAB when the tty maps them (`stty raw -crmod -tabs` is set here), nor the characters of the line editing in cooked mode."""
    os.makedirs(arbeit, exist_ok=True)
    wurzel = W.patch(emu.mutos_disk("a5120_mutos8000_root_mfm.hfe"), os.path.join(arbeit, "root.hfe"))
    g = S.Gast(os.path.join(arbeit, "g"), kernel, {"x": b"x\n"}, wurzel=wurzel, io_quelle=io_quelle, com=com)
    erg = {}
    try:
        g.boot()
        ls = [g.leitung(0), g.leitung(1)]
        g.anmelden()
        g.e.key_press(ord("z"), False, True)
        g.laufe(300_000)
        g.e.key_release(ord("z"))
        g.laufe(300_000)
        g.warte_bis(lambda: all(b"login: " in bytes(l.puffer) for l in ls), 3_000_000_000)
        for l in ls:
            l.puffer.clear()
            l.sende(b"root\r")
        g.warte_bis(lambda: all(b"# " in bytes(l.puffer) for l in ls), 3_000_000_000)
        for li in leitungen:                                     # the shell of each line stays blocked in sleep (no way back to cooked mode)
            l = ls[li]
            l.puffer.clear()
            cmd = b"/bin/stty raw -crmod -tabs echo length 0;/bin/cat >/dev/null\r"
            for i in range(0, len(cmd), 12):
                l.sende(cmd[i:i + 12])
                g.laufe(500_000)
        g.laufe(250_000_000)
        for li in leitungen:
            ls[li].puffer.clear()
        for li in leitungen:                                    # both lines at the same time
            ls[li].sende(daten)
        ziel = len(daten)
        g.warte_bis(lambda: all(len(ls[li].puffer) >= ziel for li in leitungen), 14_000_000_000, was="echo of %d bytes" % ziel)
        g.laufe(50_000_000)
        for li in leitungen:
            erg[li] = (bytes(ls[li].puffer) == daten, bytes(ls[li].puffer))
    finally:
        g.ende()
    return erg


if __name__ == "__main__":
    out = sys.argv[1]
    gr = [int(x) for x in sys.argv[2].split(",")]
    le = [int(x) for x in sys.argv[3].split(",")]
    messen(out, open(os.environ["K1520_PLUS_KERNEL"], "rb").read(), gr, le, melde=lambda r: print(json.dumps(r), flush=True),
           leser=os.environ.get("LESER", "dd"))
