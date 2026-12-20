"""Plan 64 U2: run the REAL assembler code of kernel/plus/fpemu.s on the host (Z8000 core of the emulator project, no MUTOS boot) and compare it
with the model tools/plus/fpmodell.py.  Host only, fast; exit 77 / pytest skip without the emulator project.

  assemble()   kernel/plus/fpemu.s -> bytes (z8kasm of the emulator project; the guest `as` is checked separately, see tests/test_plus_fpemu.py)
  Maschine     builds tools/plus/fpharness.cpp (g++ against core/primitives/z8000.cpp of the emulator project) and runs cases through it
  fall()       one case = FP state, 16 user registers, ps, pc, instruction words, user memory window, readable/writable ranges

The harness emulates copyin/copyout like kernel/plus/low.s (word copies, bit 0 ignored, -1 on a fault, scratch registers scrambled).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import re
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, HIER)
import emu  # noqa: E402
import fpmodell as M  # noqa: E402

QUELLE = pfade.ort("kernel", "plus", "fpemu.s")
HARNESS = os.path.join(HIER, "fpharness.cpp")
IP, RP, UFP = 0x4000, 0xF000, 0xFD5C
SIG = {0: "ok", 4: "SIGINS", 8: "SIGFPT", 10: "SIGBUS"}


def zilog(text):
    """PLZ/ASM source of the module (as of the guest) -> source of z8kasm: only the procedure body is taken."""
    z = text.split("\n")
    a = next(i for i, x in enumerate(z) if x.strip() == "E") + 1
    b = next(i for i, x in enumerate(z) if x.startswith("end _fpemu"))
    return "\n".join(z[a:b])


def assemble(arbeit, text=None):
    """-> (image bytes at 0x100, symbol dict).  Header: three words (entry, copyin stub, copyout stub)."""
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    text = open(QUELLE).read() if text is None else text
    src = "\tORG %0100\n\tDW _fpemu,%00E0,%00E8\n_u := %FC00\n_copyin := %00E0\n_copyout := %00E8\n" + zilog(text) + "\n"
    s = os.path.join(arbeit, "fpemu_host.s")
    o = os.path.join(arbeit, "fpemu_host.bin")
    sym = os.path.join(arbeit, "fpemu_host.sym")
    open(s, "w").write(src)
    r = emu.tool("z8kasm", "-o", o, "--sym", sym, "-l", s, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("z8kasm: " + r.stdout[-2000:] + r.stderr[-2000:])
    img = open(o, "rb").read()
    syms = {}
    for z in open(sym):
        m = re.match(r"\S*?%([0-9A-Fa-f]+)\s+(\S+)", z)
        if m:
            syms[m.group(2)] = int(m.group(1), 16)
    return img, syms, r.stdout


class Maschine:
    def __init__(self, arbeit, text=None):
        arbeit = os.path.abspath(arbeit)
        os.makedirs(arbeit, exist_ok=True)
        e = emu.emulator()
        exe = os.path.join(arbeit, "fpharness")
        if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(HARNESS):
            r = subprocess.run(["g++", "-O2", "-std=c++17", "-I", e, "-o", exe, HARNESS, os.path.join(e, "core", "primitives", "z8000.cpp")],
                               capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError("g++: " + r.stderr[-3000:])
        img, self.syms, self.listing = assemble(arbeit, text)
        imgf = os.path.join(arbeit, "fpemu_image.bin")
        open(imgf, "wb").write(img[0x100:] if len(img) > 0x100 and img[:0x100] == bytes(0x100) else img)
        self.exe, self.img = exe, imgf

    def lauf(self, faelle):
        """faelle: list of case lines -> list of result lines (the harness is started once per call)"""
        r = subprocess.run([self.exe, self.img], input="\n".join(faelle) + "\n", capture_output=True, text=True)
        z = r.stdout.splitlines()
        if r.returncode or len(z) != len(faelle):
            raise RuntimeError("harness: rc=%d, %d of %d lines\n%s" % (r.returncode, len(z), len(faelle), r.stderr[-500:]))
        return z


def fall(st, regs, ps, pc, worte, speicher=None, lesbar=(0x0100, 0xF000), schreibbar=(0x0100, 0xF000)):
    """case line.  st = M.FPZustand; regs = 16 ints (r15 = user stack pointer); worte = instruction words (padded to 3);
    speicher = (address, bytes) window of user memory (at most 64 bytes)."""
    w = (list(worte) + [0, 0, 0])[:3]
    wa, wb = speicher if speicher else (0, b"")
    fp = st.packen() + bytes(72)
    return "%s %s %04X %04X %s %04X %04X %04X %04X %04X %X %s" % (
        fp.hex().upper(), b"".join(v.to_bytes(2, "big") for v in regs).hex().upper(), ps, pc,
        "".join("%04X" % x for x in w), lesbar[0], lesbar[1], schreibbar[0], schreibbar[1], wa, len(wb), wb.hex().upper() or "-")


def ergebnis(zeile):
    """result line -> dict(status, rc, ps, pc, stack depth, steps, callee ok, fp (FPZustand), regs, mem)"""
    t = zeile.split()
    st = M.FPZustand.entpacken(bytes.fromhex(t[7])[:72])
    rg = [int(t[8][4 * i:4 * i + 4], 16) for i in range(16)]
    return dict(status=t[0], rc=int(t[1], 16), ps=int(t[2], 16), pc=int(t[3], 16), stack=int(t[4], 16), steps=int(t[5]), callee=t[6] == "1",
                fp=st, regs=rg, staging=bytes.fromhex(t[7])[72:], mem=bytes.fromhex(t[9]) if t[9] != "-" else b"")


def codebytes(arbeit, text=None):
    """bytes of the procedure _fpemu as the host assembler z8kasm makes them (from _fpemu to the label fpend)"""
    img, syms, _ = assemble(arbeit, text)
    base = 0x100 if len(img) < 0x100 + (syms["FPEND"] - 0x100) else 0
    if len(img) >= syms["FPEND"]:
        base = 0
    return img[syms["_FPEMU"] - base:syms["FPEND"] - base]
