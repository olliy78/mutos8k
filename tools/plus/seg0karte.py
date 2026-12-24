#!/usr/bin/env python3
"""Plan 61 M0b: the map of kernel segment 0 (doc/plus/speicher_seg0.md) as code.  One place that knows the fixed objects of kernel/plus/abs.s and
the limits around them, so that tools and tests do not carry addresses of their own.

  abs_symbole(abs_s)            {name: address} of the `$ABS` objects of abs.s
  adresse(name)                 address of one of them in the checked-in abs.s (e.g. "_rkmbox", the disk mailbox)
  karte(abs_s, ureg_c)          the checked layout: list of (start, end, name) sorted, raises ValueError on overlap / limit violation
  reserve(bss_ende, abs_s)      bytes between the end of the BSS and the first fixed object (room for text + data + BSS growth)
  uslot(ziel, defines)          slot base USLBAS of the target em256/em1024, read from param.h (plan 61 T4)
  slots_pruefen(base, c, ...)   the u slots must not overlap the BSS, the fixed block, the table of M8KBOOT or the live u
Command line: seg0karte.py   prints the map of the checked-in abs.s.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import re

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
ABS_S = pfade.ort("kernel", "plus", "abs.s")
UREG_C = pfade.ort("kernel", "c", "ureg.c")

TABELLE = 0xEB80          # configuration table of M8KBOOT (kernel/h/m8kc.h), the fixed objects must end below it
U_ADRESSE = 0xFC00        # live u (outside of the block)
TABELLE_ENDE = 0xEC00     # end of the 128 byte table of M8KBOOT
ZIELE = ("em256", "em1024")   # plan 61 T4: one kernel per target, the second with -DEM1024
NSLOTS = 4                # u slots = memory segments (plan 61 T5: 15 on the EM1024)
KEIN_OBJEKT = ("_u", "_uslot")    # symbols of abs.s that are no objects of the fixed block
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
    if kern is not None and not layout_neu(kern):
        a = ALT_POSTFACH
    else:
        a = adresse("_rkmbox", abs_s)
        if kern is not None:
            a = _postfach_im_bild(kern, a)
    return a, a + 13


def _postfach_im_bild(kern, vorgabe):
    """plan 65 L1 moved the mailbox with the switches (E838 in the plus build, E802 with all switches on = plus kernels before L1).
    rkstart loads its address with `ld rN,#_rkmbox` (21 0N hi lo); take the candidate the image really loads, else `vorgabe`."""
    kand = []
    for c in (schalter(), AN):
        a = [x for n, x, _ in layout(c) if n == "_rkmbox"][0]
        if a not in kand:
            kand.append(a)
    zahl = {a: len(re.findall(b"\x21[\x00-\x0f]" + re.escape(a.to_bytes(2, "big")), kern)) for a in kand}
    best = max(kand, key=lambda a: zahl[a])
    return best if zahl[best] else vorgabe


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


# ---- plan 65 L1: the layout follows the switches of kernel/h/param.h ----------------------------------------------------------------
PARAM_H = pfade.ort("kernel", "h", "param.h")
BSS_S = pfade.ort("kernel", "plus", "bss.s")
ABSEND = 0xE856           # end of the small objects, fixed: `cfree` (E860, 16 byte aligned) follows after a gap of 10 bytes
CFREE = 0xE860
# order of the objects in abs.s (ascending addresses within the block: cfreeli .. fdu, nofault.., mapq, mapbusy; rkmbox between lpmbx and fdbuf)
BLOCK = [("_cfreeli", lambda c: 4), ("_ttyhw", lambda c: 14 * c["ntty"]), ("_ttyobuf", lambda c: 80 * c["ntty"]), ("_lpt", lambda c: 26 * c["nlp"]),
         ("_lpbuf", lambda c: 128 * c["nlp"]), ("_lpmbx", lambda c: 14 * c["nlp"]), ("_rkmbox", lambda c: 14),
         ("_fdbuf", lambda c: 24 if c["fddrv"] else 0), ("_fdmbx", lambda c: 14 if c["fddrv"] else 0), ("_fdu", lambda c: 16 if c["fddrv"] else 0),
         ("_nofault", lambda c: 2), ("_nofhdl", lambda c: 2), ("_fpcell", lambda c: 2), ("_mapq", lambda c: 8), ("_mapbusy", lambda c: 2)]
# order of the entries in the file (as checked in since plan 61 M0b; the assembler does not care)
DATEI_REIHE = ["_cfreeli", "_ttyhw", "_ttyobuf", "_lpt", "_lpbuf", "_lpmbx", "_fdbuf", "_fdmbx", "_fdu", "_mapq", "_mapbusy", "_cfree", "_rkmbox", "_nofault",
               "_nofhdl", "_fpcell", "_absend"]


def schalter(param_h=None):
    """Switches of the plus build from kernel/h/param.h: {"ntty": n, "nlp": n, "fddrv": bool} (the `#ifdef PLUSCFG` branch)."""
    t = param_h if param_h is not None else open(PARAM_H, encoding="latin-1").read()
    m = re.search(r"#ifdef PLUSCFG\n(.*?)#else\n(.*?)#endif", t, re.S)
    if not m:
        raise ValueError("no PLUSCFG switch block in param.h")
    plus = m.group(1)
    z = {k: int(re.search(r"#define\t%s\t(\d+)" % k, plus).group(1)) for k in ("NLP", "NTTY")}
    return {"ntty": z["NTTY"], "nlp": z["NLP"], "fddrv": bool(re.search(r"^#define\tFDDRV\b", plus, re.M))}


AN = {"ntty": 4, "nlp": 2, "fddrv": True}      # all on = the scope of the plus kernel before plan 65 (and of the original)


def layout(c):
    """-> [(name, address, size)] of the fixed objects for the switches c (small objects stacked directly below _absend, then _absend, _cfree)."""
    gr = [(n, f(c)) for n, f in BLOCK]
    start = ABSEND - sum(g for _, g in gr)
    res, pos = [], start
    for n, g in gr:
        if g:
            res.append((n, pos, g))
        pos += g
    res.append(("_absend", ABSEND, 0))
    return res


def abs_s_erzeugen(c, vorlage=None, basis=None):
    """Text of kernel/plus/abs.s for the switches c and the slot base `basis` (default: that of the EM256); header and `_u` copied
    from the checked-in file."""
    if basis is None:
        basis = uslot()
    vorlage = vorlage if vorlage is not None else lies_abs()
    kopf = vorlage[:vorlage.index("$ABS")]
    ende = vorlage[vorlage.rindex("$ABS %FC00"):]
    adr = {n: a for n, a, _ in layout(c)}
    adr["_cfree"] = CFREE
    out = [kopf]
    for n in DATEI_REIHE:
        if n in adr:
            out.append("$ABS %%%04X\nG\n%s\tL\n%s:\n" % (adr[n], n, n))
    out.append("$ABS %%%04X\nG\n_uslot\tL\n_uslot:\n" % basis)
    out.append(ende)
    return "".join(out)


def bss_s_fuer(c, vorlage=None):
    """bss.s for the switches c: `_ttyt` is 60 bytes per line."""
    t = vorlage if vorlage is not None else open(BSS_S).read()
    return re.sub(r"(G\t_ttyt\tA\[%)[0-9A-F]+( B\])", lambda m: "%s%X%s" % (m.group(1), 60 * c["ntty"], m.group(2)), t)


def block_start(c):
    return layout(c)[0][1]


def ncl(ureg_c):
    m = re.search(r"^#define\s+NCLIST\s+(\d+)", ureg_c, re.M)
    if not m:
        raise ValueError("NCLIST not in ureg.c")
    return int(m.group(1))


def karte(abs_s, ureg_c, c=None):
    """-> sorted list of (start, end, name) of the fixed objects below EB80 (cfree sized from NCLIST * 16).  ValueError on overlap, on an object
    reaching the table of M8KBOOT or when an object lies above the markers (`_absend` must follow the last small object)."""
    sym = abs_symbole(abs_s)
    groessen = {n: g for n, _, g in layout(c if c is not None else schalter())}
    for n in ("_cfreeli", "_cfree", "_absend", "_rkmbox", "_u"):
        if n not in sym:
            raise ValueError("%s missing in abs.s" % n)
    obj = []
    for n, a in sym.items():
        if n in KEIN_OBJEKT:
            continue
        g = ncl(ureg_c) * 16 if n == "_cfree" else groessen.get(n)
        if g is None:
            raise ValueError("object %s of abs.s is not an object of the switch layout (seg0karte.layout)" % n)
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
    return min(a for n, a in abs_symbole(abs_s or lies_abs()).items() if n not in KEIN_OBJEKT) - bss_ende


# ---- plan 61 T4: slot base per target ------------------------------------------------------------------------------------------------
def uslot(ziel="em256", defines=(), param_h=None):
    """USLBAS of kernel/h/param.h for the target and the given -D names (the block of #ifdef KREGV_UB / EM1024 / #define USLBAS)."""
    if ziel not in ZIELE:
        raise ValueError("unknown target %s" % ziel)
    t = param_h if param_h is not None else open(PARAM_H, encoding="latin-1").read()
    an = set(defines) | ({"EM1024"} if ziel == "em1024" else set())
    aktiv, werte = [], []
    for zeile in t.splitlines():
        m = re.match(r"#(ifdef|ifndef|else|endif)\b\s*(\w*)", zeile)
        if m:
            art, name = m.groups()
            if art == "ifdef":
                aktiv.append(name in an)
            elif art == "ifndef":
                aktiv.append(name not in an)
            elif art == "else":
                aktiv[-1] = not aktiv[-1]
            else:
                aktiv.pop()
            continue
        m = re.match(r"#define\s+USLBAS\s+(0x[0-9A-Fa-f]+)", zeile)
        if m and all(aktiv):
            werte.append(int(m.group(1), 16))
    if len(werte) != 1:
        raise ValueError("USLBAS defined %d times for %s %s" % (len(werte), ziel, sorted(an)))
    return werte[0]


def slots_pruefen(basis, block, bss_ende=0, n=NSLOTS):
    """Plan 61 2.3: slots [basis, basis + n KB) at a click boundary, behind the BSS, outside the fixed block .. table of M8KBOOT, below
    the live u.  ValueError otherwise."""
    ende = basis + n * 0x400
    if basis & 0xFF:
        raise ValueError("slot base %04X is not a multiple of 256" % basis)
    if basis < bss_ende:
        raise ValueError("slot base %04X lies below the end of the BSS %04X" % (basis, bss_ende))
    if basis < TABELLE_ENDE and ende > block:
        raise ValueError("slots %04X..%04X overlap the fixed block / table of M8KBOOT %04X..%04X" % (basis, ende, block, TABELLE_ENDE))
    if ende > U_ADRESSE:
        raise ValueError("slots %04X..%04X reach into the live u (%04X)" % (basis, ende, U_ADRESSE))


def main():
    with open(UREG_C) as f:
        k = karte(lies_abs(), f.read())
    for a, e, n in k:
        print("%04X..%04X %5d  %s" % (a, e, e - a, n))
    print("limit for the BSS: %04X, table of M8KBOOT: %04X" % (k[0][0], TABELLE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
