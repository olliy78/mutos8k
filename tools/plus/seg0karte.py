#!/usr/bin/env python3
"""Plan 61 M0b: the map of kernel segment 0 (doc/plus/speicher_seg0.md) as code.  One place that knows the fixed objects of kernel/plus/abs.s and
the limits around them, so that tools and tests do not carry addresses of their own.

  abs_symbole(abs_s)            {name: address} of the `$ABS` objects of abs.s
  adresse(name)                 address of one of them in the checked-in abs.s (e.g. "_rkmbox", the disk mailbox)
  karte(abs_s, ureg_c)          the checked layout: list of (start, end, name) sorted, raises ValueError on overlap / limit violation
  reserve(bss_ende, abs_s)      bytes between the end of the BSS and the first fixed object (room for text + data + BSS growth)
Command line: seg0karte.py   prints the map of the checked-in abs.s.
"""
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
ABS_S = os.path.join(WURZEL, "kernel", "plus", "abs.s")
UREG_C = os.path.join(WURZEL, "kernel", "c", "ureg.c")

TABELLE = 0xEB80          # configuration table of M8KBOOT (kernel/h/m8kc.h), the fixed objects must end below it
U_ADRESSE = 0xFC00        # live u (outside of the block)
# size of each fixed object in bytes (from the C declarations / kernel/h/mbx.h; the end of the last one before the next start is checked, not assumed)
GROESSE = {
    "_cfreeli": 4, "_ttyhw": 56, "_ttyobuf": 320, "_lpt": 52, "_lpbuf": 256, "_lpmbx": 28, "_rkmbox": 14, "_fdbuf": 24, "_fdmbx": 14,
    "_fdu": 16, "_nofault": 2, "_nofhdl": 2, "_fpcell": 2, "_mapq": 8, "_mapbusy": 2, "_absend": 0,
}


def abs_symbole(abs_s):
    """`$ABS %ADDR` + `G` + `_name L` triples of abs.s -> {name: address}."""
    return {m.group(2): int(m.group(1), 16) for m in re.finditer(r"^\$ABS %([0-9A-F]{4})\nG\n(\w+)\tL$", abs_s, re.M)}


def lies_abs():
    with open(ABS_S) as f:
        return f.read()


def adresse(name, abs_s=None):
    return abs_symbole(abs_s or lies_abs())[name]


ALT_POSTFACH = 0xD532     # disk mailbox of the original kernel and of the plus kernels before plan 61 M0b
NEU_KENNUNG = b"\x0b\x02\xe8\x56"      # `cp r2,#E856` (end of the clear loop of `start`, _absend): marks the layout of M0b


def layout_neu(kern):
    """True when the kernel image has the fixed objects of abs.s at E536.. (plan 61 M0b), False for the original and the older plus kernels."""
    return NEU_KENNUNG in kern[0x200:0x400]


def postfach(kern=None, abs_s=None):
    """Disk mailbox (struct rkmbx, 14 bytes): (first, last) address.  Without `kern` the layout of the checked-in abs.s; with a kernel image
    (bytes) the layout of that kernel (the regression set also runs the original kernel, whose mailbox is at D532)."""
    a = adresse("_rkmbox", abs_s) if kern is None or layout_neu(kern) else ALT_POSTFACH
    return a, a + 13


def postfach_aus_log(log):
    """The mailbox range the run watched (`wpa em:A..B` with B - A = 13 in the debugger echo of `log`), else the layout of the checked-in abs.s."""
    for m in re.finditer(r"\(dbg\) wpa em:0?([0-9A-F]{4})\.\.0?([0-9A-F]{4})", log):
        a, b = int(m.group(1), 16), int(m.group(2), 16)
        if b - a == 13:
            return a, b
    return postfach()


def wpa_postfach(kern=None):
    """Debugger command that watches the disk mailbox (all accesses, K6.5 / swap load guards)."""
    von, bis = postfach(kern)
    return "wpa em:%04X..%04X" % (von, bis)


def ncl(ureg_c):
    m = re.search(r"^#define\s+NCLIST\s+(\d+)", ureg_c, re.M)
    if not m:
        raise ValueError("NCLIST not in ureg.c")
    return int(m.group(1))


def karte(abs_s, ureg_c):
    """-> sorted list of (start, end, name) of the fixed objects below EB80 (cfree sized from NCLIST * 16).  ValueError on overlap, on an object
    reaching the table of M8KBOOT or when an object lies above the markers (`_absend` must follow the last small object)."""
    sym = abs_symbole(abs_s)
    for n in ("_cfreeli", "_cfree", "_absend", "_rkmbox", "_u"):
        if n not in sym:
            raise ValueError("%s missing in abs.s" % n)
    obj = []
    for n, a in sym.items():
        if n == "_u":
            continue
        g = ncl(ureg_c) * 16 if n == "_cfree" else GROESSE.get(n)
        if g is None:
            raise ValueError("object %s of abs.s has no size in seg0karte.GROESSE" % n)
        obj.append((a, a + g, n))
    obj.sort()
    for (a1, e1, n1), (a2, e2, n2) in zip(obj, obj[1:]):
        if e1 > a2:
            raise ValueError("%s (%04X..%04X) overlaps %s (%04X)" % (n1, a1, e1, n2, a2))
    if obj[-1][1] > TABELLE:
        raise ValueError("%s ends at %04X, behind the table of M8KBOOT (%04X)" % (obj[-1][2], obj[-1][1], TABELLE))
    if sym["_absend"] != max(e for _, e, n in obj if n not in ("_cfree", "_absend")):
        raise ValueError("_absend (%04X) is not the end of the last small object" % sym["_absend"])
    return obj


def reserve(bss_ende, abs_s=None):
    """Bytes between the end of the BSS and the first fixed object."""
    return min(a for n, a in abs_symbole(abs_s or lies_abs()).items() if n != "_u") - bss_ende


def main():
    with open(UREG_C) as f:
        k = karte(lies_abs(), f.read())
    for a, e, n in k:
        print("%04X..%04X %5d  %s" % (a, e, e - a, n))
    print("limit for the BSS: %04X, table of M8KBOOT: %04X" % (k[0][0], TABELLE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
