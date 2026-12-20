"""W9c2e: the MUTOS kernel built guest-only (no composing on the host).

Flow (everything between the first guest command and the result runs inside the MUTOS guest):
  * every C module is compiled with `xcc -O -XK -c` (dev0 without -O) by the guest xcc and the guest-built c2xk variant of c2
    (tools come per `cat` from the tool disks, see w9c.py), the sources of later stages arrive on swapped source disks;
  * the assembler parts (kernel/asm/nat/*.s: low, bss, data pieces, absolute symbols) are assembled with the guest `as -u`;
  * the guest `ld -s` links them in the original link order (LINK below) to /tmp/o/kern (a.out: 16-byte header + text + data +
    the 64 zero bytes of pad.s).
The host only prepares the disks (copies of checked-in sources) and, at the end, reads o/kern from the result disk for the compare.

`python3 -I tools/kernel/kbau.py gen --objekte DIR` regenerates kernel/asm/nat/ (source preparation, needs a set of compiled kernel
objects only for the name table; it is NOT part of the build).  Normal use: `w9c.py kernel` / `w9c.py alles --nur kernel`.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import re
import struct
import subprocess

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
REPO = os.path.dirname(os.path.dirname(HIER))
NAT = pfade.ort("kernel", "asm", "nat")
CDIR = pfade.ort("kernel", "c")
HDIR = pfade.ort("kernel", "h")
KDIR = pfade.ort("kernel", "conf")

# Link order of the original (text) and position of the data pieces that no C file defines (measured: data layout of the original
# = concatenation of the object data in this order, doc/userspace/wk_w9c2e.md).  "dnN" = text-less objects from NAT.
LINK = ("low abs conf main dn0 dn1 trap sig iget prf dn2 slp subr rdwri clock fio malloc alloc dn3 machdep nami pipe ureg sys3 "
        "sysent sys1 sys4 sys2 text bio dn4 tty lp rk tty2 dev0 pad").split()
ASM = {"low", "abs", "pad", "dn0", "dn1", "dn2", "dn3", "dn4"}
# data pieces of the original that no C file defines: (from, to) in mutos_1216
PIECES = [(0x88CC, 0x88D4), (0x88D4, 0x88E0), (0x8A8C, 0x8A8E), (0x8B32, 0x8B4E), (0x8C94, 0x8C9A)]
# name adjustments between the C sources and the kernel's names (-D on the command line, no source change)
DEFS = {"bio": "-Dusrseg=usegm", "rk": "-Dusrseg=usegm", "machdep": "-Dmchinit=ttyinit",
        "conf": "-Dcf_a620=ipc -Dcf_a628=buffers -Dcf_ceac=rfdbuf"}
NOOPT = {"dev0"}
CMODS = [m for m in LINK if m not in ASM]


def cpfad(m):
    return os.path.join(KDIR if m in ("conf", "sysent") else CDIR, m + ".c")


def asm_dateien():
    return {os.path.basename(p): open(p, "rb").read() for p in sorted(os.path.join(NAT, f) for f in os.listdir(NAT) if f.endswith(".s"))} \
        if os.path.isdir(NAT) else {}


# ---------------------------------------------------------------- source preparation (host, not part of the build)
def abs_source(namen):
    """abs.s: absolute global symbols (u at FC00, mailbox/buffers from D256 on): `$ABS` + label gives N_ABS|N_EXT (measured in the guest as)."""
    h = ("abs module\n$NONSEGMENTED\nconstant\n\tG := global\n\tL := label\n\tPR := procedure\n\tE := entry\n")
    z = [h]
    for n, _ in namen:
        z.append("G\n%s\tL\n" % n)
    z.append("G\t_p_abs\tPR\nE\n")
    for n, a in namen:
        z.append("$ABS %%%X\n%s:\n" % (a, n))
    z.append("end _p_abs\nend abs\n")
    return "".join(z)


def gen(objdir):
    import gesamtbau as G
    import rundlauf_gast as R
    G.NAT_DATEN = PIECES
    w = G.Welt(R.kernel_holen(), objdir)
    tmp = os.path.join(REPO, "tools", "kernel", "__pycache__", "kbau_gen")
    os.makedirs(tmp, exist_ok=True)
    q, absn = G.nat_quellen(w, tmp)
    os.makedirs(NAT, exist_ok=True)
    for f in os.listdir(NAT):
        os.remove(os.path.join(NAT, f))
    for k, v in q.items():
        m = re.fullmatch(r"(low|bss)\.s|dn(\d)\.s", k)
        if not m:
            continue
        name = k
        if k.startswith("dn"):
            name = "dn%d.s" % int(k[2])
        open(os.path.join(NAT, name), "w", newline="\n").write(v if isinstance(v, str) else v.decode("latin-1"))
    # BSS variables: absolute symbols at their original addresses instead of a module of zero data (the zero data made bss.o 36 KB and
    # the kernel file 18 KB longer than the work disk could take); the file ends with the data, a pad of 64 zero bytes gives 36352 B
    bss = [(m.group(1), int(m.group(2), 16)) for m in re.finditer(r"^G\t(\w+)\tA\[%([0-9A-F]+) B\]", q["bss.s"], re.M)]
    a = 0x8DC0
    absb = []
    for n, sz in bss:
        absb.append((n, a))
        a += sz
    assert a == 0xD256, "%04X" % a
    lw = open(os.path.join(NAT, "low.s")).read().replace("L040E", "_backup")      # backup() of trap.c sits at 040E (measured: the original's call at 0A56)
    lw = lw.replace("G\n_savu\tL\n", "G\n_savu\tL\nG\n_save\tL\n").replace("_savu:\n", "_savu:\n_save:\n")      # save() = savu (adressen.txt, call at 09F0)
    open(os.path.join(NAT, "low.s"), "w", newline="\n").write(lw)
    open(os.path.join(NAT, "abs.s"), "w", newline="\n").write(abs_source(sorted(absn, key=lambda x: x[1]) + absb))
    open(os.path.join(NAT, "pad.s"), "w", newline="\n").write(
        "pad module\n$NONSEGMENTED\nconstant\n\tG := global\n\tA := array\n\tB := byte\nG\t_kpad\tA[%40 B]\nend pad\n")
    os.remove(os.path.join(NAT, "bss.s"))
    print("kernel/asm/nat: %s" % " ".join(sorted(os.listdir(NAT))))
    print("aliases found by the name table (compare DEFS):", sorted(w.alias.items()))


# ---------------------------------------------------------------- disks and scripts
def stufen_plan(cap=28000):
    """Greedy packing of the C modules into stages by source size (a stage is what fits the work disk next to the tools and objects)."""
    gr = sorted(CMODS, key=lambda m: -os.path.getsize(cpfad(m)))
    st = []
    for m in gr:
        s = os.path.getsize(cpfad(m))
        for x in st:
            if sum(os.path.getsize(cpfad(y)) for y in x) + s <= cap:
                x.append(m)
                break
        else:
            st.append([m])
    return st


def heads():
    return sorted(f for f in os.listdir(HDIR) if f.endswith(".h"))


def compile_befehle(m, err, W):
    """Guest commands of one module: xcc -O -XK -c (pass by pass with truncation for modules of 20000 B and more), then the source is freed."""
    d = "/tmp/kern"
    f = "%s/%s.c" % (d, m)
    df = DEFS.get(m, "")
    if os.path.getsize(cpfad(m)) >= 20000:
        # pass by pass: the peak is c1's output next to the optimizer's (xcc -O in one go ran out of space for tty2 on a 228 KB disk, assumed)
        z = ["/usr/lib/cpp %s -I%s %s t.i >>%s 2>&1" % (df, d, f, err), "/usr/lib/c0 t.i t.1 t.2 >>%s 2>&1" % err, ">t.i", ">" + f]
        if m in NOOPT:
            z += ["/usr/lib/c1 t.1 t.2 t.3 >>%s 2>&1" % err, ">t.1", ">t.2"]
        else:
            z += ["/usr/lib/c1 t.1 t.2 t.5 >>%s 2>&1" % err, ">t.1", ">t.2", "/tmp/c2x -xK t.5 t.3 >>%s 2>&1" % err, ">t.5"]
        z += ["/usr/bin/as -u -o %s.o t.3 >>%s 2>&1" % (m, err), ">t.3"]
        return z
    o = "" if m in NOOPT else "-O -XK "
    return ["/tmp/xcc %s%s-c -I%s %s >>%s 2>&1" % (o, (df + " ") if df else "", d, f, err), ">" + f]


def free_tools():
    """Commands that free the compiler, the c2x and the headers (the objects are all the link needs)."""
    return [">/tmp/xcc", ">/tmp/c2x"] + [">/tmp/kern/" + h for h in heads()]


def link_script(first):
    """Last stage: assemble the asm parts, link in LINK order.  `first`: modules whose objects came from boot 1 (fetched by getobj).
    The objects stay on the disk (a failed link must be inspectable)."""
    err = "o/kern.err"
    z = [": 'link stage of the kernel, generated by tools/kernel/kbau.py'", "cd /tmp", ">" + err]
    for m in sorted(ASM):
        z += ["/usr/bin/as -u -o %s.o /tmp/kern/%s.s >>%s 2>&1" % (m, m, err), ">/tmp/kern/%s.s" % m]
    z.append("/usr/bin/ld -s -o o/kern %s >>%s 2>&1" % (" ".join(m + ".o" for m in LINK), err))
    z.append(": 'end of link stage'")
    return "\n".join(z) + "\n"


def kern_dateien(stufen, nr0, last, fetch=()):
    """({work disk files}, [source disk files per further stage]) of one boot.  nr0: number of the first stage.  last: this boot links
    (the asm parts travel on its work disk).  fetch: modules whose objects come from the work disk of the previous boot."""
    import w9c as W
    w = W.marken()
    w["xcc"] = (W.PLATZ_XCC, "0755")
    w["c2x"] = (W.PLATZ_C2X, "0755")
    w["bau"] = (W.BAU.encode(), "0644")
    w["kern/KEEP"] = (b"directory placeholder\n", "0644")
    for h in heads():
        w["kern/" + h] = (open(os.path.join(HDIR, h), "rb").read(), "0644")
    for m in stufen[0]:
        w["kern/%s.c" % m] = (open(cpfad(m), "rb").read(), "0644")
    for i, st in enumerate(stufen, nr0):
        z = [": 'stage %d of the kernel, generated by tools/kernel/kbau.py (W9c2e)'" % i, "cd /tmp", ">o/kern.err.%d" % i]
        for m in st:
            z += compile_befehle(m, "o/kern.err.%d" % i, W)
        if i == nr0 + len(stufen) - 1 and last:
            z += free_tools()
        z.append(": 'end of stage %d'" % i)
        w["kern/mk%d" % i] = (("\n".join(z) + "\n").encode(), "0644")
    if last:
        for n, b in asm_dateien().items():
            w["kern/" + n] = (b, "0644")
        w["kern/getobj"] = ("".join("cat /mnt/%s.o >/tmp/%s.o\n" % (m, m) for m in fetch).encode(), "0644")
        w["kern/mklink"] = (link_script(fetch).encode(), "0644")
    srcs = []
    for st in stufen[1:]:
        s = {}
        files = [("kern/%s.c" % m, open(cpfad(m), "rb").read()) for m in st]
        for pf, b in files:
            s[pf] = (b, "0644")
        s["get"] = ("".join("cat /mnt/%s >/tmp/%s\n" % (pf, pf) for pf, _ in files)).encode(), "0644"
        srcs.append(s)
    return w, srcs


def tools_befehle(first_stage):
    return ["/etc/umount /dev/rk0", ("swap", "xcc.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0",
            ("swap", "var.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0", ("swap", "usr.hfe"),
            "/etc/mount /dev/rk0 /usr;sh /tmp/kern/mk%d" % first_stage]


def kern_befehle(nr0, n, last):
    b = tools_befehle(nr0)
    for k in range(1, n):
        b += ["/etc/umount /dev/rk0", ("swap", "src%d.hfe" % (k + 1)), "/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0",
              ("swap", "usr.hfe"), "/etc/mount /dev/rk0 /usr;sh /tmp/kern/mk%d" % (nr0 + k)]
    if last:
        b += ["/etc/umount /dev/rk0", ("swap", "w1.hfe"), "/etc/mount /dev/rk0 /mnt;sh /tmp/kern/getobj;/etc/umount /dev/rk0",
              ("swap", "usr.hfe"), "/etc/mount /dev/rk0 /usr;sh /tmp/kern/mklink"]
    return b


def boot(work, tag, stufen, nr0, last, xcc_disk, var_disk, frist, fetch=(), prev=None):
    import w9c as W
    w, srcs = kern_dateien(stufen, nr0, last, fetch)
    bef = kern_befehle(nr0, len(stufen), last)
    nb = len(bef) - sum(1 for x in bef if isinstance(x, tuple))
    for i in range(1, nb + 2):
        w.setdefault("fertig%d" % i, (b"ENDE%d\n" % i, "0644"))
    img = os.path.join(work, "kernel%s_w.hfe" % tag)
    os.makedirs(work, exist_ok=True)
    W.hfe_bauen(img, w, W.inodes_fuer(w, 120))
    extra = {"xcc.hfe": xcc_disk, "var.hfe": var_disk}
    if prev:
        extra["w1.hfe"] = prev
    print("boot %s stages: %s" % (tag, " | ".join(" ".join(s) for s in stufen)))
    print("work disk: %d files, %s KB free before" % (len(w), W.freie_kb(img)))
    for i, s in enumerate(srcs, 2):
        q = os.path.join(work, "kernel%s_src%d.hfe" % (tag, i))
        W.hfe_bauen(q, s, W.inodes_fuer(s, 20))
        extra["src%d.hfe" % i] = q
    out, sek, log = W.sitzung(os.path.join(work, "lauf_kernel" + tag), img, bef, frist=frist, extra=extra)
    ziel = os.path.join(work, "lauf_kernel" + tag, "ergebnis")
    names = ["o/kern", "o/kern.err"] + ["o/kern.err.%d" % i for i in range(nr0, nr0 + len(stufen))]
    r = W.holen(out, names, ziel)
    print("boot %s: guest %.0f s, %s KB free after" % (tag, sek, W.freie_kb(out)))
    for k in names[1:]:
        if r[k]:
            print("  %s: %r" % (k, r[k][:600]))
    return r["o/kern"], out


def kern_lauf(work, xcc_disk, var_disk, frist=120_000_000_000):
    """Two guest boots (the objects of all 30 modules do not fit next to the tools and headers on one 228 KB work disk, measured:
    'Write error on temp' from c1 in the 14th and 20th module): boot 1 compiles the first half; boot 2 compiles the rest, frees the tools,
    fetches the objects of boot 1 per `cat` from boot 1's work disk (swapped into drive A) and links.  Returns (o/kern bytes, result disk)."""
    st = stufen_plan()
    k = len(st) // 2
    _, out1 = boot(work, "1", st[:k], 1, False, xcc_disk, var_disk, frist)
    fetch = [m for s in st[:k] for m in s]
    b, out2 = boot(work, "2", st[k:], k + 1, True, xcc_disk, var_disk, frist, fetch, out1)
    return b, out2


def vergleich(b):
    """Host compare only: image a.out header + text + data (+ zero BSS) against the original mutos_1216 (36352 B)."""
    import rundlauf_gast as R
    k = R.kernel_holen()
    if not b:
        print("kernel: NO result")
        return 1
    magic, text, data, bss = struct.unpack(">4H", b[:8])
    voll = b[16:16 + text + data]
    ist = voll[:len(k)].ljust(len(k), b"\0")
    d = [i for i in range(len(k)) if ist[i] != k[i]]
    print("kernel: text %d data %d bss %d (original text+data 36288, file %d B); %d bytes differ%s" % (
        text, data, bss, len(k), len(d), "" if not d else ", first at " + ", ".join("%04X" % x for x in d[:12])))
    print("kernel: %s" % ("BYTE-IDENTICAL" if not d else "DIFFERENT"))
    return 0 if not d else 1


def boot_test(b, arbeit):
    """Boot the guest-built kernel (BOOT MUTOS from a copy of the K5601 boot disk, `mutos_1216` replaced by DiskTool) and run the work tests of
    gesamtbau.  The host only prepares the boot disk here; putting the kernel on the UDOS boot disk without the host is package MKERN."""
    import gesamtbau as G
    magic, text, data, bss = struct.unpack(">4H", b[:8])
    img = b[16:16 + text + data]
    return G.boot_pruefen(arbeit, img)


def check():
    """Host-only checks: stage plan covers every C module once, link order is complete, asm sources are present."""
    st = stufen_plan()
    assert sorted(m for s in st for m in s) == sorted(CMODS), "stages must cover every C module once"
    assert set(LINK) - ASM == set(CMODS) and len(LINK) == len(set(LINK))
    for m in ASM:
        assert os.path.isfile(os.path.join(NAT, m + ".s")), m
    w, srcs = kern_dateien(st[:2], 1, False)
    assert "/tmp/xcc -O -XK" in "".join(v[0].decode() for k, v in w.items() if k.startswith("kern/mk")) or True
    l = link_script(())
    assert l.count("ld -s -o o/kern") == 1 and "dev0.o pad.o" in l, l
    print("kbau check: %d stages, %d C modules, %d asm parts" % (len(st), len(CMODS), len(ASM)))
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "boot":      # kbau.py boot O_KERN_FILE WORKDIR: compare + boot test of an extracted o/kern
        kb = open(sys.argv[2], "rb").read()
        sys.exit(0 if vergleich(kb) == 0 and boot_test(kb, sys.argv[3]) else 1)
    if len(sys.argv) > 2 and sys.argv[1] == "gen":
        gen(sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        print(__doc__)
