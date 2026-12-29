#!/usr/bin/env python3
"""Build EMTEST.COM, the CP/A diagnostic of the EM1024/MMU board.

  build.py            build emtest.com (checked in)
  build.py --check    rebuild and compare with the checked-in emtest.com (0 equal, 1 differs, 77 no tool chain)
  build.py --out FILE emtest
  build.py clean

Tool chain of the emulator project (never copied): tools/cpm_bau.py (M80 + LINKMT under cparun,
CPA_TOOLS=<path>) and z8kasm (built by tools/dev.sh, or Z8KASM=<path>).

Generated into the Z80 source (;%INCLUDE):
  fwmain.inc     U8001 image of the automatic tests (src/fwmain.s)
  stN.inc        U8001 step programs (src/stN.s)
  clk.inc        U8001 loop of the clock measurement (src/clk.s)
  steps.inc      the bus cycles of each step program, from SPEC below and the assembled words
  pins.inc       where to probe: pins of the CPU socket and of the address latches, from the netlist
"""
import os
import pathlib
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import emu  # noqa: E402

# Bus cycles of the step programs.  One entry per instruction: (words, data cycles).
# Data cycles: ("R"|"W", offset, value)   word in segment 0
#              ("RB"|"WB", offset, value) byte; even address = AD8..15, odd = AD0..7
#              ("IN"|"OUT", port, value)  standard I/O; ("SOUT", port, value) special I/O
#              ("SR"|"SW", offset, value) system stack
#              ("X", offset)              read that violates the protection
# value None = not defined, "XX.." in the two halves of a word: (hi, lo) with None.
# "normal" switches to the normal mode for all following cycles.
TAIL = [(1, []), (1, [])]                                   # MBIT, JR MI (MSET follows the request)
SPEC = {
    1: ("Reset und Befehlsholen (NOP, LD, Speicher)",
        [(1, []), (2, []), (3, [("W", 0x2000, 0x1234)]), (3, [("R", 0x2000, 0x1234)])]),
    2: ("Adressleitungen (Muster 5555/AAAA)",
        [(2, []), (3, [("W", 0x5554, 0x5555)]), (2, []), (3, [("W", 0xAAAA, 0xAAAA)]), (3, [("R", 0x5554, 0x5555)]),
         (3, [("R", 0xAAAA, 0xAAAA)]), (3, [("W", 0xFFFE, 0x5555)]), (3, [("R", 0xFFFE, 0x5555)])]),
    3: ("Bytezugriffe (gerade = AD8..15, ungerade = AD0..7)",
        [(2, []), (3, [("WB", 0x2000, 0xA5)]), (3, [("WB", 0x2001, 0x5A)]), (3, [("R", 0x2000, 0xA55A)]),
         (3, [("RB", 0x2000, 0xA5)]), (3, [("RB", 0x2001, 0x5A)])]),
    4: ("E/A: A33/A35, Status-8 (ACH = 5AH), Mapperregister",
        [(2, []), (2, [("OUT", 0x0080, 0xA505)]), (2, [("IN", 0x0080, (0x5A, None))]), (1, []),
         (2, [("SOUT", 0x0000, 0x0000)]), (3, [("W", 0x2000, (0x5A, None))])]),
    5: ("Stapel (PUSH/POP, Status 9)",
        [(3, []), (2, []), (1, [("SW", 0x1FEE, 0x1357)]), (1, [("SR", 0x1FEE, 0x1357)])]),
    6: ("Schutzverletzung: V = 0 gelesen im Normalmodus (LED SEGT)",
        [(3, []), (1, []), (1, []), (2, []), (1, []), (2, []), (2, []), (2, []),
         (1, [("W", None, 0x0001)]), (2, []), (2, []), (1, [("W", None, 0x0103)]), (2, []), (1, []), (1, [("W", None, 0x0000)]), (2, []), (2, [("SOUT", 0, 0x0050)]),
         (2, []), (1, []), "normal", (3, [("X", 0x2000)])]),
}
# window addresses of the table writes of program 6 (segment 64)
TABLE6 = [0x0800, 0x1000, 0x2000]

ST_IF1, ST_IFN, ST_DATA, ST_STACK, ST_IO, ST_SIO = 0x0D, 0x0C, 0x08, 0x09, 0x02, 0x03
F_READ, F_BYTE, F_NORMAL, F_LOX, F_HIX, F_VIOL = 1, 2, 4, 8, 16, 128
RESET_CYCLES = 3                                            # FCW, PC segment, PC offset


def cycles(nr, image):
    """[(status, flags, segment, address, data)] of one step program, and the index where the loop starts."""
    word = lambda a: int.from_bytes(image[a:a + 2], "big")
    out = [(ST_IFN, F_READ, 0, a, word(a)) for a in (2, 4, 6)]
    pc, normal, table = 0x100, 0, iter(TABLE6)
    spec = SPEC[nr][1] + (TAIL if nr != 6 else [])
    for item in spec:
        if item == "normal":
            normal = F_NORMAL
            continue
        n, data = item
        for k in range(n):
            out.append((ST_IF1 if k == 0 else ST_IFN, F_READ | normal, 0, pc, word(pc)))
            pc += 2
        for d in data:
            kind, adr = d[0], d[1]
            seg, val, fl = 0, d[2] if len(d) > 2 else None, normal
            st = {"R": ST_DATA, "W": ST_DATA, "RB": ST_DATA, "WB": ST_DATA, "X": ST_DATA, "SR": ST_STACK,
                  "SW": ST_STACK, "IN": ST_IO, "OUT": ST_IO, "SOUT": ST_SIO}[kind]
            if kind in ("R", "RB", "IN", "SR", "X"):
                fl |= F_READ
            if kind in ("RB", "WB"):
                fl |= F_BYTE
                fl |= F_LOX if not adr & 1 else F_HIX
                val = val << 8 if not adr & 1 else val
            if kind == "X":
                fl |= F_VIOL | F_LOX | F_HIX
                val = 0
            if adr is None:                                 # table window of program 6
                seg, adr = 64, next(table)
            if isinstance(val, tuple):
                hi, lo = val
                fl |= (F_HIX if hi is None else 0) | (F_LOX if lo is None else 0)
                val = (hi or 0) << 8 | (lo or 0)
            out.append((st, fl, seg, adr, val))
    if nr != 6:                                             # MSET and "JR DONE" are only fetched after the request
        if word(pc) != 0x7B08:
            raise RuntimeError("st%d: SPEC ends at %04X, expected MSET there, found %04X" % (nr, pc, word(pc)))
        return out, RESET_CYCLES
    if word(pc) != 0xE800:
        raise RuntimeError("st6: SPEC ends at %04X, expected 'JR START2' there, found %04X" % (pc, word(pc)))
    return out, len(out)


def z8kasm():
    p = os.environ.get("Z8KASM")
    return p if p else emu.binary("z8kasm")


def assemble(name, build_dir, run):
    binary = os.path.join(build_dir, name + ".bin")
    run([z8kasm(), "-s", "-o", binary, str(HERE / "src" / (name + ".s"))], cwd=build_dir)
    with open(binary, "rb") as f:
        return f.read()


def db(label, data, comment):
    lines = ["; " + comment, label + ":"]
    for i in range(0, len(data), 12):
        lines.append("\tDB\t" + ",".join("0%02XH" % b for b in data[i:i + 12]))
    return lines + [label + "E:"]


def pins():
    """Text lines with the probe points, derived from the netlist."""
    import netzliste
    board = netzliste.bau()

    def net_pin(ref, net):
        for num, n in board.parts[ref].nets.items():
            if n == net:
                return int(num)
        raise RuntimeError("net %s not on %s" % (net, ref))

    cpu = lambda names: " ".join("%s=%d" % (n, net_pin("U401", n)) for n in names)
    out = ["Messpunkte am CPU-Sockel U401 (Signal=Pin):"]
    for k in (0, 8):
        out.append("  " + cpu(["AD%d" % i for i in range(k, k + 8)]))
    out.append("  " + cpu(["ST0", "ST1", "ST2", "ST3", "SN0", "SN1", "SN2", "SN3", "SN6"]))
    out.append("  R/W=%d N/S=%d B/W=%d /MREQ=%d /DS=%d" % tuple(net_pin("U401", n) for n in
                                                              ("RW", "NS", "BW", "NMREQ16", "NDS")) +
               " /AS=%d /WAIT=%d /SEGT=%d CLK=%d" % tuple(net_pin("U401", n) for n in ("NAS", "NWAIT16", "NSEGT", "CLK")))
    out.append("Adresslatch (Adressbit=Baustein.Pin), LA/MA1..11 = A1..A11:")
    where = []
    for bit in range(16):
        net = ("LA%d" if bit == 0 or bit > 11 else "MA%d") % bit
        for ref in ("U407", "U408"):
            if net in board.parts[ref].nets.values():
                where.append("A%d=%s.%d" % (bit, ref, net_pin(ref, net)))
                break
        else:
            raise RuntimeError("address bit %d not on the latches" % bit)
    for k in range(0, 16, 6):
        out.append("  " + " ".join(where[k:k + 6]))
    return out


def prestage(build_dir):
    cpm = emu.cpm_bau()

    def write(name, lines):
        with open(os.path.join(build_dir, name), "w", encoding="ascii") as f:
            f.write("\n".join(lines) + "\n")

    fw = assemble("fwmain", build_dir, cpm.run)
    if len(fw) > 0x1800:
        raise RuntimeError("fwmain.s reaches into the mailbox (%d bytes)" % len(fw))
    write("fwmain.inc", db("FWIMG", fw, "fwmain.s, %d bytes" % len(fw)))
    steps = ["STPTAB:"] + ["\tDW\tSTP%d" % n for n in SPEC]
    for n, (title, _) in SPEC.items():
        image = assemble("st%d" % n, build_dir, cpm.run)
        write("st%d.inc" % n, db("ST%dIMG" % n, image, "st%d.s" % n))
        cyc, loop = cycles(n, image)
        steps += ["; program %d: %d cycles" % (n, len(cyc)), "STP%d:" % n,
                  "\tDW\tST%dIMG, ST%dIMGE-ST%dIMG, STN%d" % (n, n, n, n),
                  "\tDB\t%d, %d" % (len(cyc), loop)]
        for st, fl, seg, adr, val in cyc:
            steps += ["\tDB\t0%02XH,0%02XH,%d" % (st, fl, seg), "\tDW\t0%04XH,0%04XH" % (adr, val)]
    for n, (title, _) in SPEC.items():
        steps += ["STN%d:\tDB\t'%s$'" % (n, title)]
    write("steps.inc", steps)
    clk = assemble("clk", build_dir, cpm.run)
    write("clk.inc", db("CLKIMG", clk, "clk.s, %d bytes" % len(clk)))
    write("pins.inc", ["PINTXT:"] + ["\tDB\t'%s',13,10" % t for t in pins()] + ["\tDB\t'$'"])


def program():
    return emu.cpm_bau().Programm("emtest", str(HERE), prestage)


def main():
    if emu.fehlt():
        print("UEBERSPRUNGEN: Emulatorprojekt nicht gefunden (K1520EMU)")
        return 77
    return emu.cpm_bau().hauptprogramm([program()], __doc__)


if __name__ == "__main__":
    sys.exit(main())
