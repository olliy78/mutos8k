#!/usr/bin/env python3
"""c2fnvgl (W7w): count the lines in which a function of a c2 output (.s, `~~name:` sections) differs from the original `as`.

  c2fnvgl.py X.s FUNC [--show]      one function of `as` (a name of BEREICH/START)
  c2fnvgl.py X.s all                the five functions of BEREICH, one line each
  c2fnvgl.py X.s FUNC --adr HEX [--prog PROG] [--grenze HEX] [--show]
                                    any function of any program: its entry in userspace/PROG/work/PROG.lst (the range ends at
                                    the next `CALL csv`); --grenze = lowest address that counts as a data/text address (default:
                                    0x4800 for as, else REQUIRED: e.g. the end of the program's own code, so that smaller
                                    immediates stay numbers).  Reference: doc/werkzeugkette/hostc2.md.

Both sides are normalised (label numbers, addresses, jr/jp, condition names) so that only the instruction sequence counts; the
original is taken from userspace/as/work/as.lst by address range.  The number is the diff-style count: lines only in the
original plus lines only in the built text (difflib.SequenceMatcher, no autojunk).  Run with python3 -I.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import difflib
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LST = pfade.ort("userspace", "as", "work", "as.lst")
GRENZE = 0x4800     # immediates/addresses from here up to F000 are addresses (as: inside the libc/data area), below are numbers
# address ranges in as.lst (from one `CALL csv` to the next)
BEREICH = {"inlist": (0x1476, 0x14A6), "cpool": (0x3EC0, 0x3F72), "iniput": (0x40A4, 0x4298),
           "mkpair": (0x1AB6, 0x1B2A), "yylex": (0x0AA8, 0x1330)}
# W7w step 14: more functions; the end of a range is the next `CALL csv` of as.lst (see ende())
START = {"input": 0x09D4, "cmp8": 0x14B0, "labsym": 0x16A0, "opclass": 0x181A, "stpush": 0x3D6C, "secsel": 0x3FB0,
         "inibyte": 0x4298, "kwlook": 0x46DA, "symdump": 0x38B6}
CC = {"NE": "NZ", "EQ": "Z", "ULT": "C", "UGE": "NC"}


def norm(t):
    """one instruction line (guest assembler source or listing text) -> comparable form"""
    t = t.upper().replace("\t", " ")
    t = re.sub(r"\s+", " ", t.strip())
    t = re.sub(r"%0*([0-9A-F]+)", lambda m: "%" + m.group(1), t)
    # labels, external names, csv/cret -> L
    t = re.sub(r"\bL(?=[0-9A-F]*\d)[0-9A-F]+\b|\b_[A-Z0-9_]+\b|\bCSV\b|\bCRET\b", "L", t)
    t = re.sub(r"\bFP\b", "R14", t)
    t = re.sub(r"\bSP\b", "R15", t)
    t = re.sub(r"^(JP|JR|CALL) (\w+) L$", lambda m: m.group(1) + " " + CC.get(m.group(2), m.group(2)) + ",L", t)
    t = t.replace("#L", "#ADDR")
    t = re.sub(r"#%([0-9A-F]+)", lambda m: "#ADDR" if GRENZE <= int(m.group(1), 16) < 0xF000 else m.group(0), t)
    t = re.sub(r"^JR ", "JP ", t)
    t = re.sub(r"(?<![#\w(])%([0-9A-F]{4})\b(?!\()", lambda m: "L" if GRENZE <= int(m.group(1), 16) < 0xF000 else m.group(0), t)
    t = re.sub(r"#%?[0-9A-F]*\+L\b|#L\+%?[0-9A-F]+", "#ADDR", t)
    t = re.sub(r"%[0-9A-F]+\+L\b", "L", t)

    def imm(m):
        v = int(m.group(1), 16)
        return "#%d" % v if v < GRENZE else "#%d" % (v - 65536) if v >= 0xF000 else m.group(0)
    t = re.sub(r"#%([0-9A-F]+)\b", imm, t)
    t = re.sub(r"(?<![#\w])%([0-9A-F]+)\(", lambda m: "%d(" % (int(m.group(1), 16) if int(m.group(1), 16) < 0xF000 else int(m.group(1), 16) - 65536), t)
    t = re.sub(r"-%([0-9A-F]+)\(", lambda m: "-%d(" % int(m.group(1), 16), t)
    t = re.sub(r"#-%([0-9A-F]+)\b", lambda m: "#-%d" % int(m.group(1), 16), t)
    return t


def aus_s(pfad, name):
    """normalised instruction list of the section `~~name:` of a c2 output"""
    on = False
    out = []
    for l in open(pfad, encoding="latin-1"):
        l = l.rstrip("\n")
        if l.startswith("~~"):
            on = l[2:-1] == name
            continue
        if not on or not l or l.endswith(":") or l.split()[0] in ("E", "I", "end", "X", "G") or l.startswith("~"):
            continue
        out.append(norm(l))
    return [x for x in out if not re.match(r"^\$|^WV|^BV|^I$", x)]


def aus_lst(lo, hi, lst=LST):
    out = []
    for l in open(lst):
        try:
            a = int(l[:4], 16)
        except ValueError:
            continue
        if lo <= a < hi:
            out.append(norm(l[24:]))
    return [x for x in out if not re.match(r"^\$|^WV|^BV|^I$", x)]


def ende(lo, lst=None):
    """address of the next `CALL csv` after the entry lo in the listing"""
    st = [int(l[:4], 16) for l in open(lst or LST) if l[:4].strip() and re.match(r"[0-9A-F]{4}  ", l) and "CALL csv" in l]
    return min(a for a in st if a > lo)


def vergleich(pfad, name, zeigen=False, adr=None, lst=None):
    """number of differing lines (diff style) of function `name` (adr: its entry in lst, for functions outside BEREICH/START)"""
    lst = lst or LST
    if adr is not None:
        lo, hi = adr, ende(adr, lst)
    elif name in BEREICH:
        lo, hi = BEREICH[name]
    else:
        lo = START[name]
        hi = ende(lo, lst)
    o, b = aus_lst(lo, hi, lst), aus_s(pfad, name)
    sm = difflib.SequenceMatcher(None, o, b, autojunk=False)
    n = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        n += (i2 - i1) + (j2 - j1)
        if zeigen:
            print("==", tag)
            for x in o[i1:i2]:
                print("  O", x)
            for x in b[j1:j2]:
                print("  B", x)
    return n


def opt(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def main(argv):
    global GRENZE
    pfad, was = argv[1], argv[2]
    prog = opt(argv, "--prog") or "as"
    lst = pfade.ort("userspace", prog, "work", prog + ".lst")
    if opt(argv, "--grenze"):
        GRENZE = int(opt(argv, "--grenze"), 16)
    elif prog != "as":
        sys.exit("--grenze HEX is required for a program other than as")
    adr = int(opt(argv, "--adr"), 16) if opt(argv, "--adr") else None
    if was == "all":
        print(" ".join("%s %d" % (n, vergleich(pfad, n)) for n in BEREICH))
    else:
        print(vergleich(pfad, was, "--show" in argv, adr, lst))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
