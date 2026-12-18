"""Plan 65 L4 step 1: measure the receive path mutoscpa -> kernel on tty1 (X6) / tty2 (X5).

For every burst size the host sends the bytes at full line speed (9600 baud) into a line whose tty is in raw mode without echo (`stty raw -echo length 0`)
and a `dd bs=1 count=N` is reading it.  The harness samples the ring QUEUE_TTYn of mutoscpa every 10 000 machine cycles (write and read index) and V_VERLUST:
pushed = characters the ISR put into the ring, popped = characters the main loop gave to the kernel (one vector interrupt each), dropped = ring full.
Machine clock 2.4576 MHz: 2560 cycles per character at 9600 baud 7O1 (960 characters/s).

  python3 -I tools/plus/seriell_burst.py DIR 40,64,128,200,448 0,1      (K1520_PLUS_KERNEL, K1520EMU set)
"""
import sys, os, json, importlib.util as U
HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
for d in ('tools/plus', 'tools', 'tools/disks'):
    sys.path.insert(0, os.path.join(ROOT, d))
import seriell_lauf as S, wurzel_tty2 as W
sp = U.spec_from_file_location('cpab', os.path.join(ROOT, 'mutos_io/cpa/build.py')); B = U.module_from_spec(sp); sp.loader.exec_module(B)
K = os.environ['K1520_PLUS_KERNEL']
OUT = sys.argv[1]
SIZES = [int(x) for x in sys.argv[2].split(',')]
LINES = [int(x) for x in sys.argv[3].split(',')]
import emu, subprocess, tempfile
q = emu.mutos_disk('a5120_mutos8000_root_mfm.hfe')
_t = tempfile.mkdtemp(prefix='ddget_')
subprocess.run(emu.tool_cmd('k1520disktool') + ['get', emu.mutos_disk('a5120_mutos8000_cmd_mfm.hfe'), 'bin/dd', '--to', _t], check=True, stdout=subprocess.DEVNULL)
DD = open(os.path.join(_t, 'bin', 'dd'), 'rb').read()
os.makedirs(OUT, exist_ok=True)
root = W.patch(q, OUT + '/root.hfe')
g = S.Gast(OUT + '/g', open(K, 'rb').read(), {"x": b"x\n", "dd": DD}, wurzel=root)
m = B.marken()
res = []
try:
    g.boot()
    ls = [g.leitung(0), g.leitung(1)]
    g.anmelden()
    g.e.key_press(ord('z'), False, True); g.laufe(300_000); g.e.key_release(ord('z')); g.laufe(300_000)
    g.warte_bis(lambda: all(b"login: " in bytes(l.puffer) for l in ls), 3_000_000_000)
    for l in ls: l.puffer.clear(); l.sende(b"root\r")
    g.warte_bis(lambda: all(b"# " in bytes(l.puffer) for l in ls), 3_000_000_000)
    rd = lambda a: g.e.mem_read(a)
    for li in LINES:
        l = ls[li]; qa = m['QUEUE_TTY%d' % (li + 1)]; vv = m['V_VERLUST']
        for n in SIZES:
            l.puffer.clear()
            cmd = ("/bin/stty raw -echo length 0;/mnt/dd of=/tmp/rx%d bs=1 count=%d\r" % (li, n)).encode()
            for i in range(0, len(cmd), 12):
                l.sende(cmd[i:i + 12]); g.laufe(500_000)
            g.laufe(150_000_000)
            v0 = rd(vv); w0, r0 = rd(qa), rd(qa + 1)
            def lvl(w, r): return (w - r) % 40
            samples = []; pushes = 0; pops = 0; pw, pr = w0, r0; cyc = 0
            burst = bytes((i * 7 + 33) % 94 + 33 for i in range(n))   # printable, no CR/LF/XON/XOFF issues
            l.sende(burst)
            while cyc < 12_000_000:
                cyc += g.e.run(10_000)
                for x in g.leitungen: x.lies()
                w, r = rd(qa), rd(qa + 1)
                pushes += (w - pw) % 40; pops += (r - pr) % 40; pw, pr = w, r
                samples.append((cyc, pushes, pops, lvl(w, r)))
            loss = (rd(vv) - v0) & 0xFF
            g.laufe(400_000_000)
            done = b"records" in bytes(l.puffer)
            # time (cycles) at which the last character was pushed and popped
            tp = next((c for c, p, o, _ in samples if p >= pushes), None)
            to = next((c for c, p, o, _ in samples if o >= pops), None)
            tp0 = next((c for c, p, o, _ in samples if p >= 1), None)
            maxlvl = max(s[3] for s in samples)
            r = dict(line=li, n=n, pushed=pushes, popped=pops, dropped=loss, dd_done=done, max_ring=maxlvl, first_push=tp0, last_push=tp, last_pop=to)
            print(json.dumps(r), flush=True); res.append(r)
            if not done:
                miss = max(n - (pushes), 0)
                l.sende(b"z" * (n - pushes + 0)); g.laufe(300_000_000)
                if b"records" not in bytes(l.puffer):
                    l.sende(b"z" * 40); g.laufe(300_000_000)
            l.sende(b"/bin/stty -raw echo\n"); g.laufe(300_000_000)
            l.sende(b"\r"); g.laufe(200_000_000)
finally:
    json.dump(res, open(OUT + '/res.json', 'w'))
    g.ende()
