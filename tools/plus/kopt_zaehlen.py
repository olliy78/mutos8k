#!/usr/bin/env python3
"""Plan 62 O0: size inventory and size-optimisation candidates of the mutos-plus kernel (host only, nothing is changed).

Sizes are those of the kernel as built; the candidates are counted with every C module run through c2 (dev0 is built
without -O today, listed as candidate of its own).  Input: the kernel corpus tests/data/hostc2/kernel_plus.tar.gz (c1 output of all C modules, tools/plus/kopt_korpus.py).  Every module
built with -O runs through the shipped c2 on the host (tools/userspace/hostc2.py), the assembler modules of kernel/plus are read as
they are.  A length model of the MUTOS `as` dialect gives the size of every instruction; with --binaer the model is checked against
the kernel built in the guest (every `call csv` of every function must lie at the predicted address).  All candidates are counted on
the c2 output, so the counts are those a new c2 rule would see.  The rules are explained at the functions z_*.

  python3 -I tools/plus/kopt_zaehlen.py [--binaer disks/gebaut/mutos_1216.plus-f5] [--funktionen] [--stellen KEY]
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import OrderedDict, defaultdict

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(WURZEL, "tools", "userspace"))
KORPUS = os.path.join(WURZEL, "tests", "data", "hostc2", "kernel_plus.tar.gz")
PLUS = pfade.ort("kernel", "plus")

# --------------------------------------------------------------------------------------------------------------- length model
# Lengths in bytes of the nonsegmented Z8001 forms (a5120emu core/primitives/z8000/z8k_table.h).  Operand classes:
# R register, I immediate, N indirect @Rn, M memory (direct or indexed: one extension word)
REG = re.compile(r"^(r[0-9]+|rr[0-9]+|rq[0-9]+|rl[0-7]|rh[0-7]|SP|FP)$")
EINWORT = ("ret", "iret", "halt", "nop", "di", "ei", "ldctl", "exts", "extsb", "extsl", "jr", "calr", "djnz", "dbjnz", "sc", "ldk",
           "resflg", "setflg", "comflg", "mset", "mres", "mbit", "rrdb", "rldb", "rl", "rr", "rlc", "rrc", "rlb", "rrb", "rlcb", "rrcb")
SCHIEBEN = ("sla", "sll", "sra", "srl", "slab", "sllb", "srab", "srlb", "slal", "slll", "sral", "srll", "sda", "sdl", "sdal", "sdll")
EINOP = ("clr", "clrb", "test", "testb", "testl", "com", "comb", "neg", "negb", "tset", "tsetb")
ZWEIWORT = ("ldir", "ldirb", "lddr", "lddrb", "ldi", "ldib", "cpir", "cpirb", "in", "out", "inb", "outb", "lda", "ldar", "ldr")


def klasse(op):
    if op.startswith("#"):
        return "I"
    if REG.match(op):
        return "R"
    if op.startswith("@"):
        return "N"
    return "M"


def befehlslaenge(mn, ops):
    """Bytes of one instruction; raises ValueError for an unknown mnemonic."""
    k = [klasse(o) for o in ops]
    mem = "M" in k
    if mn in ("jp", "call"):
        return 2 if ops[-1].startswith("@") else 4
    if mn in EINWORT:
        return 2
    if mn in SCHIEBEN or mn in ZWEIWORT:
        return 4
    if mn == "ldps":
        return 4 if mem else 2
    if mn == "ldm":
        return 6 if mem else 4
    if mn in ("ld", "ldb", "ldl"):
        if k == ["R", "I"]:
            return {"ld": 4, "ldb": 2, "ldl": 6}[mn]
        n = 4 if mem else 2
        return n + 2 if "I" in k else n           # ld mem,#imm / ld @r,#imm
    if mn in ("cp", "cpb", "add", "addb", "sub", "subb", "and", "andb", "or", "orb", "xor", "xorb", "addl", "subl", "cpl",
              "adc", "sbc", "mult", "div", "multl", "divl"):
        n = 4 if mem else 2
        if "I" in k:
            n += 4 if mn in ("addl", "subl", "cpl", "multl", "divl") else 2
        return n
    if mn in ("push", "pushl"):
        return 4 if mem or k[-1] == "I" else 2
    if mn in EINOP or mn in ("pop", "popl", "inc", "incb", "dec", "decb", "ex", "exb"):
        return 4 if mem else 2
    if mn in ("set", "setb", "res", "resb", "bit", "bitb"):
        if k[1] == "R":
            return 4
        return 4 if mem else 2
    raise ValueError("unknown instruction %s %s" % (mn, ",".join(ops)))


# ----------------------------------------------------------------------------------------------------------------------- parser
class Item:
    """one instruction or data statement: sect = 'text'|'data'|'bss', mn = mnemonic (data: WV BV LV REL EVEN), func = owner or None"""
    __slots__ = ("sect", "mn", "ops", "labels", "func", "len", "off", "zeile")

    def __init__(self, sect, mn, ops, labels, func, ln, zeile):
        self.sect, self.mn, self.ops, self.labels, self.func, self.len, self.zeile = sect, mn, ops, labels, func, ln, zeile
        self.off = 0

    def __repr__(self):
        return "%s %s" % (self.mn, ",".join(self.ops))


class Modul:
    def __init__(self, name, text):
        self.name = name
        self.items = {"text": [], "data": [], "bss": []}
        self.funktionen = OrderedDict()      # name -> (first, last+1) index into items['text']
        self.groesse = {"text": 0, "data": 0, "bss": 0}
        self.even = 0                        # padding bytes of $EVEN
        self._lesen(text)
        code = self.items["text"]
        self.marken = {m: i for i, it in enumerate(code) for m in it.labels}
        self.datenmarken = {m: i for i, it in enumerate(self.items["data"]) for m in it.labels}

    def _lesen(self, text):
        in_proc, wahl, func, name_pr = False, None, None, None
        offene = defaultdict(list)           # section -> labels waiting for their statement
        pos = {"text": 0, "data": 0, "bss": 0}
        lines = text.split("\n")
        kopf = True
        for nr, zeile in enumerate(lines, 1):
            z = re.sub(r"!.*?!", "", zeile).strip()
            if not z:
                continue
            if kopf:                         # module header with the `constant` definitions, ends at the first other statement
                if z.endswith("module") or z in ("constant", "$NONSEGMENTED") or ":=" in z:
                    continue
                kopf = False
            for st in z.split(";"):
                st = st.strip()
                if not st:
                    continue
                sect = wahl or ("text" if in_proc else "data")
                m = re.match(r"^([A-Za-z_~][\w~]*):(?!=)\s*(.*)$", st)
                if m:
                    offene[sect].append(m.group(1))
                    st = m.group(2)
                    if not st:
                        continue
                teile = st.split(None, 1)
                mn, rest = teile[0], teile[1].strip() if len(teile) > 1 else ""
                if mn in ("G", "I", "X") and not rest:
                    continue
                if mn == "X":
                    continue
                if mn in ("G", "I"):
                    mn2 = rest.split()
                    if len(mn2) == 2 and mn2[1] == "PR":
                        name_pr = mn2[0]
                    continue
                if ":=" in st:
                    continue
                m = re.match(r"^\S+\s+(PR|L)$", st)
                if m:
                    if m.group(1) == "PR":
                        name_pr = st.split()[0]
                    continue
                if mn == "E" and not rest:
                    in_proc, func, wahl = True, name_pr, None
                    self.funktionen[func] = (len(self.items["text"]), None)
                    continue
                if mn == "end":
                    if func and rest == func:
                        self.funktionen[func] = (self.funktionen[func][0], len(self.items["text"]))
                        in_proc, func, wahl = False, None, None
                    continue
                if mn == "$DATA":
                    wahl = "data"
                    continue
                if mn == "$CODE":
                    wahl = None
                    continue
                if mn == "$SECTION":
                    if rest.startswith("BSS"):
                        wahl = "bss"
                    elif rest.startswith("c"):
                        wahl = "data"
                    continue
                if mn in ("$SDEFAULT",):
                    wahl = "data" if wahl == "bss" else wahl
                    continue
                if mn in ("$ABS", "$NONSEGMENTED"):
                    continue
                if mn in ("jr", "jp", "djnz", "dbjnz"):      # `jr eq L1`: condition and target are separated by white space
                    ops = rest.replace(",", " ").split()
                else:
                    ops = [o.strip() for o in rest.split(",")] if rest else []
                if mn == "$EVEN":
                    n = pos[sect] & 1
                    self.even += n
                    mn, ln = "EVEN", n
                elif mn == "$REL":
                    m = re.match(r"^\$\+%([0-9A-F]+)$", rest)
                    mn, ln = "REL", int(m.group(1), 16)
                elif mn in ("WV", "BV", "LV", "WVAL", "BVAL"):
                    ln = {"WV": 2, "BV": 1, "LV": 4}[mn] * len(ops)
                elif mn in ("A", "A["):
                    continue
                elif re.match(r"^[\w~]+$", mn) and rest.startswith("A["):        # G _x A[%n B] / bss.s
                    n = int(re.match(r"A\[%([0-9A-F]+) B\]", rest).group(1), 16)
                    self.items["bss"].append(Item("bss", "REL", [rest], [mn], None, n, nr))
                    pos["bss"] += n
                    continue
                else:
                    ln = befehlslaenge(mn, ops)
                it = Item(sect, mn, ops, offene.pop(sect, []), func if sect == "text" else None, ln, nr)
                it.off = pos[sect]
                pos[sect] += ln
                self.items[sect].append(it)
        self.even += sum(pos[s] & 1 for s in pos)        # as/ld give every section of a module an even length
        self.groesse = {s: pos[s] + (pos[s] & 1) for s in pos}


def bss_s(text):
    """[(name, size)] of kernel/plus/bss.s"""
    return [(m.group(1), int(m.group(2), 16)) for m in re.finditer(r"^G\t(\w+)\tA\[%([0-9A-F]+) B\]", text, re.M)]


# -------------------------------------------------------------------------------------------------------------------- the kernel
def korpus_lesen(pfad=KORPUS):
    """-> ({module: c1 output text}, {module: cc flags}, ORIGIN text)"""
    s0, flags, origin = {}, {}, ""
    with tarfile.open(pfad) as t:
        for m in t.getmembers():
            d = t.extractfile(m).read().decode("latin-1")
            if m.name == "FLAGS":
                flags = {z.split(None, 1)[0]: z.split(None, 1)[1] for z in d.splitlines()}
            elif m.name == "ORIGIN":
                origin = d
            else:
                s0[m.name[:-3]] = d
    return s0, flags, origin


# The guest c2 decides `djnz` from leftover heap content (fault F6, doc/system/bekannte_fehler.md), which no host build can reproduce:
# in these loops (module, label) the guest kernel has `dec; jr ne` where the host c2 writes `djnz`.  Measured on mutos_1216.plus-f5
# (only the loops at 3F06H and 7718H are `djnz` there); the check against the binary fails when the corpus moves them.
GAST_OHNE_DJNZ = (("bio", "L83"), ("rdwri", "L49"), ("subr", "L47"))


def wie_gast(modul, text):
    for m, marke in GAST_OHNE_DJNZ:
        if m == modul:
            text = re.sub(r"^djnz\t(r\d+),%s$" % marke, r"dec\t\1,#%%1\njr\tne\t%s" % marke, text, flags=re.M)
    return text


def c2_lauf(s0, flags, variante=None):
    """-> {module: assembler text as the guest cc would assemble it}: -O modules through the host c2 (timeout: it hangs on bad input)"""
    import hostc2
    res = {}
    with hostc2.sperre(), tempfile.TemporaryDirectory() as d:
        if hostc2.veraltet(variante):
            hostc2.bauen(variante)
        for m, t in s0.items():
            if "-O" not in flags[m].split():
                res[m] = t
                continue
            ein, aus = os.path.join(d, m + ".s0"), os.path.join(d, m + ".s")
            open(ein, "w", encoding="latin-1").write(t)
            r = subprocess.run([hostc2.exe(variante), ein, aus], capture_output=True, timeout=60)
            if r.returncode:
                raise RuntimeError("c2 %s: rc %d %s" % (m, r.returncode, r.stderr))
            res[m] = wie_gast(m, open(aus, encoding="latin-1").read())
    return res


def bindereihenfolge():
    """module names in the order of OBJS of kernel/plus/Makefile"""
    mk = open(os.path.join(PLUS, "Makefile")).read()
    return re.search(r"^OBJS = (.*)$", mk, re.M).group(1).replace(".o", "").split()


class Kern:
    def __init__(self, texte):
        """texte: {C module: assembler text}; the assembler modules come from kernel/plus"""
        self.module = []
        for n in bindereihenfolge():
            t = texte[n] if n in texte else open(os.path.join(PLUS, n + ".s"), encoding="latin-1").read()
            self.module.append(Modul(n, t))
        self.c = [m for m in self.module if m.name in texte]
        self.basis, pos = {}, 0
        for m in self.module:
            self.basis[m.name] = pos
            pos += m.groesse["text"]
        self.text = pos
        self.data = sum(m.groesse["data"] for m in self.module)

    def pruefen(self, binaer):
        """compare with the guest-built kernel file: -> (functions whose `call csv` is at the predicted address, all functions)"""
        stellen = []
        for m in self.module:
            for it in m.items["text"]:
                if it.mn == "call" and it.ops == ["csv"]:
                    stellen.append(self.basis[m.name] + it.off)
        low = self.module[0]
        csv = self.basis[low.name] + low.items["text"][low.marken["csv"]].off
        muster = bytes((0x5F, 0x00, csv >> 8, csv & 0xFF))
        return sum(1 for s in stellen if binaer[s:s + 4] == muster), len(stellen)


# ----------------------------------------------------------------------------------------------------------------- flow helpers
CRET = ["cret"]


def ist_sprung(it):
    return it.mn in ("jr", "jp")


def unbedingt(it):
    return ist_sprung(it) and len(it.ops) == 1 or it.mn in ("ret", "iret")


def ziel(it):
    return it.ops[-1]


def tabellenziele(m, func):
    """labels in the jump tables of the module (WV Lxx) that lie inside func"""
    a, b = m.funktionen[func]
    return [i for d in m.items["data"] if d.mn == "WV" for o in d.ops if o in m.marken for i in [m.marken[o]] if a <= i < b]


def nachfolger(m, i):
    """-> (list of successor indices inside the text, leaves) with leaves in (None, 'cret', 'weg' = unknown)"""
    it = m.items["text"][i]
    weiter = [i + 1] if i + 1 < len(m.items["text"]) and m.items["text"][i + 1].func == it.func else []
    if it.mn == "djnz":
        return [m.marken[it.ops[-1]]] + weiter, None
    if it.mn in ("ret", "iret"):
        return [], "cret"
    if not ist_sprung(it):
        return weiter, None if weiter else "weg"
    t = ziel(it)
    rest = [] if len(it.ops) == 1 else weiter
    if t == "cret":
        return rest, "cret"
    if t.startswith("@"):
        return tabellenziele(m, it.func) + rest, None
    if t not in m.marken:
        return rest, "weg"
    return [m.marken[t]] + rest, None


def regnr(name):
    """register operand -> set of (word register, half) halves: half 0 = high, 1 = low"""
    m = re.match(r"^(rr|rq|rl|rh|r)([0-9]+)$", name)
    if not m:
        return {(15, 0), (15, 1)} if name == "SP" else {(14, 0), (14, 1)} if name == "FP" else set()
    art, n = m.group(1), int(m.group(2))
    if art == "rl":
        return {(n, 1)}
    if art == "rh":
        return {(n, 0)}
    return {(n + k, h) for k in range({"r": 1, "rr": 2, "rq": 4}[art]) for h in (0, 1)}


def gelesen_geschrieben(it):
    """-> (halves read, halves fully overwritten) of one instruction; conservative (unknown -> read)"""
    mn, ops = it.mn, it.ops
    lies, schreib = set(), set()
    addr = set()
    for o in ops:
        if not REG.match(o):
            for r in re.findall(r"\b(rr[0-9]+|r[0-9]+|SP|FP)\b", o):
                addr |= regnr(r)
    direkt = [regnr(o) if REG.match(o) else set() for o in ops]
    if mn in ("ld", "ldb", "ldl", "ldk", "lda", "pop", "popl"):
        schreib = direkt[0] if direkt else set()
        for d in direkt[1:]:
            lies |= d
    elif mn in ("clr", "clrb"):
        schreib = direkt[0]
    elif mn in ("xor", "xorb", "sub", "subb", "subl") and len(ops) == 2 and ops[0] == ops[1]:
        schreib = direkt[0]
    else:
        for d in direkt:
            lies |= d
    return lies | addr, schreib


def tot_nach(m, start, reg):
    """True when word register `reg` is never read before it is overwritten on any path from text index `start` on.
    At `cret` r2/r3 (the return value) count as read; a call destroys r0..r7 (caller saved, arguments are on the stack)."""
    offen = [(start, frozenset({(reg, 0), (reg, 1)}))]
    gesehen = set()
    while offen:
        i, lebt = offen.pop()
        if (i, lebt) in gesehen:
            continue
        gesehen.add((i, lebt))
        it = m.items["text"][i]
        lies, schreib = gelesen_geschrieben(it)
        if lies & lebt:
            return False
        lebt = lebt - schreib
        if it.mn == "call" and reg < 8:
            lebt = frozenset()
        if not lebt:
            continue
        nach, blatt = nachfolger(m, i)
        if blatt == "weg" or (blatt == "cret" and reg in (2, 3)):
            return False
        offen.extend((j, lebt) for j in nach)
    return True


def flags_frisch(m, i):
    """the successors of the conditional jump at i do not branch on the flags again"""
    nach, _ = nachfolger(m, i)
    return all(not (ist_sprung(m.items["text"][j]) and len(m.items["text"][j].ops) == 2) for j in nach)


# ------------------------------------------------------------------------------------------------------------------- candidates
class Zaehler:
    def __init__(self):
        self.stellen = defaultdict(list)     # key -> [(module, function, bytes, description)]

    def neu(self, key, modul, func, byte, info=""):
        self.stellen[key].append((modul, func, byte, info))

    def summe(self, key):
        return len(self.stellen[key]), sum(s[2] for s in self.stellen[key])


def sp_bezug(it):
    return it.mn in ("push", "pushl", "pop", "popl", "call", "calr") or any(re.search(r"\b(SP|r15)\b", o) for o in it.ops)


def ist_inc_sp(it):
    return it.mn in ("inc", "add") and len(it.ops) == 2 and it.ops[0] == "SP" and it.ops[1].startswith("#")


def wert(o):
    s = o.lstrip("#")
    neg = s.startswith("-")
    s = s.lstrip("-")
    v = int(s[1:], 16) if s.startswith("%") else int(s)
    return -v if neg else v


def pfad_nur_cret(m, i):
    """every path behind text index i ends in cret without touching the stack pointer"""
    offen, gesehen = list(nachfolger(m, i)[0]), set()
    if nachfolger(m, i)[1] == "weg":
        return False
    while offen:
        j = offen.pop()
        if j in gesehen:
            continue
        gesehen.add(j)
        it = m.items["text"][j]
        nach, blatt = nachfolger(m, j)
        if not ist_sprung(it) and sp_bezug(it) or ist_sprung(it) and ziel(it).startswith("@") or blatt == "weg":
            return False
        offen.extend(nach)
    return True


def z_totes_inc(m, z):
    """A2: `inc SP,#n` behind which only `cret` uses the stack (cret reloads SP from FP).  A3: behind `call _panic`."""
    tot = set()
    code = m.items["text"]
    for i, it in enumerate(code):
        if not ist_inc_sp(it):
            continue
        if pfad_nur_cret(m, i):
            z.neu("inc_tot", m.name, it.func, it.len)
            tot.add(i)
        elif i and code[i - 1].mn == "call" and code[i - 1].ops == ["_panic"]:
            z.neu("inc_panic", m.name, it.func, it.len)
            tot.add(i)
    return tot


def z_jp_jr(m, z):
    """A1: `jp [cc,]L` with L inside the range of `jr` (-256..+254 bytes from the next instruction), relaxed to a fixed point"""
    code = m.items["text"]
    kurz = set()
    while True:
        off, p = [], 0
        for i, it in enumerate(code):
            off.append(p)
            p += 2 if i in kurz else it.len
        neu = {i for i, it in enumerate(code) if i not in kurz and it.mn == "jp" and ziel(it) in m.marken
               and -256 <= off[m.marken[ziel(it)]] - (off[i] + 2) <= 254}
        if not neu:
            break
        kurz |= neu
    for i in sorted(kurz):
        z.neu("jp_jr", m.name, code[i].func, 2, "bedingt" if len(code[i].ops) == 2 else "unbedingt")


def z_cret(m, z):
    """A4: several `jp cret` within `jr` range: one stays, the others become `jr` to it (+6 cycles each).  Greedy interval cover."""
    stellen = [it for it in m.items["text"] if it.mn == "jp" and ziel(it) == "cret"]
    i = 0
    while i < len(stellen):
        p = stellen[i].off
        anker = i          # the last one still reachable from p; conditional jumps cannot be the target
        for j in range(i, len(stellen)):
            if len(stellen[j].ops) == 1 and stellen[j].off - (p + 2) <= 254:
                anker = j
        if len(stellen[anker].ops) != 1:
            i += 1
            continue
        a = stellen[anker].off
        j = i
        while j < len(stellen) and -256 <= a - (stellen[j].off + 2) <= 254:
            if j != anker:
                z.neu("cret", m.name, stellen[j].func, 2)
            j += 1
        i = max(j, anker + 1)


def _jcc(code, i, bedingungen):
    return i < len(code) and ist_sprung(code[i]) and len(code[i].ops) == 2 and code[i].ops[0] in bedingungen


def _keine_marke(code, i, j):
    return j <= len(code) and all(not code[k].labels for k in range(i + 1, j))


def z_bit_zeichen(m, z):
    """A5 bit test: `ldb rlN,X; xorb rhN,rhN; and rN,#2^k; jr eq/ne` -> `bitb X,#k`; `ld rN,X; and rN,#2^k; jr` -> `bit X,#k`.
    A6 character compare: `ldb rlN,X; xorb rhN,rhN; cp rN,#k<256 | test rN; jr cc` -> `cpb X,#k | testb X`.
    Both need rN dead behind the branch (keys without suffix); sites where rN stays alive are counted as `*_lebt` with 0 bytes."""
    code = m.items["text"]
    for i, it in enumerate(code):
        if it.mn not in ("ld", "ldb") or len(it.ops) != 2 or it.ops[1].startswith("#"):
            continue
        d, src = it.ops
        x = re.match(r"^rl([0-7])$" if it.mn == "ldb" else r"^r([0-9]+)$", d)
        if not x:
            continue
        n = int(x.group(1))
        j = i + 1
        if it.mn == "ldb":
            if not (j < len(code) and code[j].mn == "xorb" and code[j].ops == ["rh%d" % n] * 2):
                continue
            j += 1
        if j >= len(code) or not _keine_marke(code, i, j + 2):
            continue
        op, br = code[j], j + 1
        alt = sum(c.len for c in code[i:j + 1])
        reg = "r%d" % n
        if op.mn == "and" and op.ops[0] == reg and op.ops[1].startswith("#") and _jcc(code, br, ("eq", "ne")):
            k = wert(op.ops[1]) & 0xFFFF
            if k == 0 or k & (k - 1) or (it.mn == "ldb" and k > 0x80):
                continue
            neu = befehlslaenge("bitb" if it.mn == "ldb" else "bit", [src, "#0"])
            key = "bit"
        elif it.mn == "ldb" and op.mn == "test" and op.ops == [reg] and _jcc(code, br, ("eq", "ne")):
            neu = befehlslaenge("testb", [src])
            key = "zeichen"
        elif it.mn == "ldb" and op.mn == "cp" and op.ops[0] == reg and re.match(r"^#(%[0-9A-F]+|\d+)$", op.ops[1]) \
                and 0 <= wert(op.ops[1]) < 256 and _jcc(code, br, ("eq", "ne", "ult", "uge", "ugt", "ule", "c", "nc", "lt", "ge", "gt", "le")):
            neu = befehlslaenge("cpb", [src, "#0"])
            key = "zeichen" if code[br].ops[0] not in ("lt", "ge", "gt", "le") else "zeichen_vz"
        else:
            continue
        if tot_nach_sprung(m, br, n) and flags_frisch(m, br):
            z.neu(key, m.name, it.func, alt - neu)
        else:
            z.neu(key.split("_")[0] + "_lebt", m.name, it.func, 0)


def tot_nach_sprung(m, br, n):
    nach, blatt = nachfolger(m, br)
    if blatt == "weg" or (blatt == "cret" and n in (2, 3)):
        return False
    return all(tot_nach(m, j, n) for j in nach)


def register(code):
    res = set()
    for it in code:
        lies, schreib = gelesen_geschrieben(it)
        res |= {r for r, _ in lies | schreib}
    return res


def z_blatt(m, z):
    """B1 leaf function without frame: no call but `call csv`, no locals (negative FP offsets, FP as value), no stack use, the
    register variables (r8..r13) fit into r6/r7 (`blatt`) or r4..r7 (`blatt4`) that the body does not use.  Saves `call csv` and
    2 bytes per `jp cret` (-> `ret`)."""
    for f, (a, b) in m.funktionen.items():
        code = m.items["text"][a:b]
        if not (code and code[0].mn == "call" and code[0].ops == ["csv"]):
            continue
        rumpf = code[1:]
        gut = True
        for it in rumpf:
            if it.mn in ("call", "calr", "push", "pushl", "pop", "popl") or any(re.search(r"\b(SP|r15)\b", o) for o in it.ops):
                gut = False
            for o in it.ops:
                if re.search(r"\bFP\b|\br14\b", o) and not re.match(r"^%?[0-9A-F]+\(FP\)$", o):
                    gut = False
        if not gut:
            continue
        regs = register([i for i in rumpf if not (ist_sprung(i) and ziel(i) == "cret")]) - {14, 15}
        var = {r for r in regs if 8 <= r <= 13}
        byte = 4 + 2 * sum(1 for it in rumpf if ist_sprung(it) and ziel(it) == "cret" and it.mn == "jp")
        for key, frei in (("blatt", (6, 7)), ("blatt4", (4, 5, 6, 7))):
            if len(var) <= len([r for r in frei if r not in regs]):
                z.neu(key, m.name, f, byte, "%d Registervariablen" % len(var))


def z_merge(m, z, tot):
    """A8: two `inc SP,#n` in one basic block (no label, no jump, no `ld @SP` between): the first one can go into the second"""
    letzt = None
    for i, it in enumerate(m.items["text"]):
        if it.labels or ist_sprung(it) or it.func is None or any(o == "@SP" for o in it.ops[:1]) and it.mn not in ("push", "pushl"):
            letzt = None
        if ist_inc_sp(it) and i not in tot:
            if letzt is not None and wert(letzt.ops[1]) + wert(it.ops[1]) <= 16:
                z.neu("inc_zus", m.name, it.func, letzt.len)
            letzt = it


def z_kette(m, z):
    """A7: a jump whose target is an unconditional jump.  Bytes only for the intermediate jump that nothing else reaches."""
    code = m.items["text"]
    zu = defaultdict(list)
    for i, it in enumerate(code):
        if ist_sprung(it) and ziel(it) in m.marken:
            zu[m.marken[ziel(it)]].append(i)
    tabellen = {m.marken[o] for d in m.items["data"] if d.mn == "WV" for o in d.ops if o in m.marken}
    for j, it in enumerate(code):
        if not (ist_sprung(it) and len(it.ops) == 1 and ziel(it) in m.marken and m.marken[ziel(it)] != j and zu.get(j)):
            continue
        tot = j > 0 and unbedingt(code[j - 1]) and j not in tabellen
        z.neu("kette", m.name, it.func, it.len if tot else 0, "%d Spruenge" % len(zu[j]))


def z_calr(kern, m, z):
    """B2: `call` to a function of the same module in `calr` range (target - next instruction in -4094..4096); `calr_fern` = other
    modules (needs a new relocation in as/ld).  Current layout, no iteration."""
    alle = {}
    for x in kern.module:
        for i, it in enumerate(x.items["text"]):
            for lab in it.labels:
                if lab.startswith("_") or lab in ("csv", "cret"):
                    alle[lab[:8]] = kern.basis[x.name] + it.off
        for f, (a, b) in x.funktionen.items():
            if a < len(x.items["text"]):
                alle[f[:8]] = kern.basis[x.name] + x.items["text"][a].off
    eigene = {f[:8] for f in m.funktionen}
    for it in m.items["text"]:
        if it.mn != "call" or it.ops[0].startswith("@"):
            continue
        t = it.ops[0][:8]
        if t == "csv" or t not in alle:
            continue
        d = alle[t] - (kern.basis[m.name] + it.off + 2)
        if -4094 <= d <= 4096:
            z.neu("calr" if t in eigene else "calr_fern", m.name, it.func, 2, t)


def adressiert(kern):
    """names (8 characters) whose address is taken (tables of conf.c/sysent.c, `#_f`): such a function cannot go"""
    res = set()
    for m in kern.module:
        for s in ("text", "data"):
            for it in m.items[s]:
                if s == "data" or it.mn not in ("call", "jp"):
                    res |= {x[:8] for o in it.ops for x in re.findall(r"_\w+", o)}
    return res


def stummel(kern):
    """{name8: (name, module, size, 'leer'|'minimal')}: functions that do nothing (`ret` or `call csv; jp cret`) or only set registers
    (e.g. `return (0)`), and whose address is not taken"""
    adr = adressiert(kern)
    res = OrderedDict()
    for m in kern.c:
        for f, (a, b) in m.funktionen.items():
            code = m.items["text"][a:b]
            rumpf = [i for i in code if not (i.mn == "call" and i.ops == ["csv"]) and i.mn != "ret" and not (ist_sprung(i) and ziel(i) == "cret")]
            nur_register = len(rumpf) <= 1 and all(i.mn in ("ld", "ldk", "xor", "clr") and i.ops[0].startswith("r") for i in rumpf)
            if nur_register and f[:8] not in adr:
                res[f[:8]] = (f, m.name, sum(i.len for i in code), "leer" if not rumpf else "minimal")
    return res


def z_stummel(kern, z):
    """source level (Plan 62 3.1): empty and minimal functions.  A call site of an empty one costs the directly preceding pushes,
    the `call` and the `inc SP` behind it (lower bound: the evaluation of the arguments is not counted)."""
    st = stummel(kern)
    for f, mod, byte, art in st.values():
        z.neu("stummel_" + art, mod, f, byte, f)
    for m in kern.module:
        code = m.items["text"]
        for i, it in enumerate(code):
            if it.mn != "call" or it.ops[0][:8] not in st:
                continue
            art = st[it.ops[0][:8]][3]
            byte, j = it.len, i - 1
            while j >= 0 and code[j].mn in ("push", "pushl") and not code[j + 1].labels:
                byte += code[j].len
                j -= 1
            if i + 1 < len(code) and ist_inc_sp(code[i + 1]):
                byte += code[i + 1].len
            z.neu("aufruf_" + art, m.name, it.func, byte, it.ops[0])


def texte(m):
    """string constants of the module: compiler labels L<n> in data followed by bytes ending with 0 -> [(label, bytes)]"""
    res, akt, lab = [], [], None
    for it in m.items["data"]:
        if it.labels:
            lab, akt = (it.labels[-1] if re.match(r"^L\d+$", it.labels[-1]) else None), []
        if lab and it.mn == "BV":
            akt.extend(wert(o) & 0xFF for o in it.ops)
            if akt and akt[-1] == 0:
                res.append((lab, bytes(akt)))
                lab, akt = None, []
        elif it.mn != "EVEN":
            lab = None
    return res


def zaehlen(kern, gebaut=None):
    """kern: all modules through c2 (alles_o).  gebaut: the kernel as built; the difference of the module sizes is the candidate `ohne_o`."""
    z = Zaehler()
    if gebaut:
        for alt, neu in zip(gebaut.module, kern.module):
            if alt.groesse["text"] != neu.groesse["text"]:
                z.neu("ohne_o", alt.name, "-", alt.groesse["text"] - neu.groesse["text"])
    for m in kern.c:
        tot = z_totes_inc(m, z)
        z_jp_jr(m, z)
        z_cret(m, z)
        z_bit_zeichen(m, z)
        z_blatt(m, z)
        z_merge(m, z, tot)
        z_kette(m, z)
        z_calr(kern, m, z)
    z_stummel(kern, z)
    return z


KANDIDATEN = [("ohne_o", "Q Modul ohne -O mit c2 (dev0)"), ("inc_tot", "A2 totes inc SP vor cret"), ("inc_panic", "A3 inc SP hinter panic"), ("jp_jr", "A1 jp -> jr"),
              ("cret", "A4 gemeinsames jp cret"), ("bit", "A5 Bittest"), ("zeichen", "A6 Zeichentest (eq/ne/vorzeichenlos)"),
              ("zeichen_vz", "A6 Zeichentest (vorzeichenbehaftet)"), ("bit_lebt", "A5 Muster, Register lebt"),
              ("zeichen_lebt", "A6 Muster, Register lebt"), ("kette", "A7 Sprung auf Sprung"), ("inc_zus", "A8 Bereinigung zusammenlegen"),
              ("blatt", "B1 Blatt ohne Rahmen (r6/r7)"), ("blatt4", "B1 Blatt ohne Rahmen (r4..r7)"), ("calr", "B2 calr im Modul"),
              ("calr_fern", "B2 calr modulueber. (Linker)"), ("stummel_leer", "Q leere Funktionen"), ("aufruf_leer", "Q Aufrufe leerer F."),
              ("stummel_minimal", "Q minimale Funktionen"), ("aufruf_minimal", "Q Aufrufe minimaler F.")]


def bericht(kern, z, bss_liste, funktionen=False, stellen=None, out=print):
    out("Modul       Text  Daten    BSS (statisch)  Funktionen")
    for m in kern.module:
        out("%-10s %5d  %5d  %5d  %3d" % (m.name, m.groesse["text"], m.groesse["data"], m.groesse["bss"] if m.name != "bss" else 0,
                                          len(m.funktionen)))
    out("Summe      %5d  %5d  (Text+Daten %d); bss.s %d" % (kern.text, kern.data, kern.text + kern.data, sum(g for _, g in bss_liste)))
    out("")
    out("%-40s %6s %6s" % ("Kandidat", "Zahl", "Byte"))
    for k, name in KANDIDATEN:
        out("%-40s %6d %6d" % ((name,) + z.summe(k)))
    out("")
    alle = [(m.name, s) for m in kern.c for s in texte(m)]
    inhalt = [s for _, (_, s) in alle]
    doppelt = sum(len(s) for s in inhalt) - sum(len(s) for s in set(inhalt))
    suffix = sum(len(s) for s in set(inhalt) if any(t != s and t.endswith(s) for t in set(inhalt)))
    out("Texte: %d Ketten, %d Byte; Dubletten %d Byte, teilbare Suffixe %d Byte" % (len(alle), sum(map(len, inhalt)), doppelt, suffix))
    out("Ausrichtungsluecken (Modulende und $EVEN): %d Byte; ungerade BSS-Felder in bss.s: %d" % (sum(m.even for m in kern.module), sum(g & 1 for _, g in bss_liste)))
    out("Groesste BSS-Felder: " + ", ".join("%s %d" % x for x in sorted(bss_liste, key=lambda x: -x[1])[:14]))
    if funktionen:
        out("")
        for m in kern.c:
            for f, (a, b) in m.funktionen.items():
                out("%-8s %-10s %5d" % (m.name, f, sum(i.len for i in m.items["text"][a:b])))
    if stellen:
        for s in z.stellen[stellen]:
            out("%s %s %d %s" % s)


def kern_aus_korpus(pfad=KORPUS, alles_o=False):
    """alles_o: also the modules built without -O (dev0) go through c2 -- the state on which the c2 rules are counted (the guest
    kernel, and with it the check of the length model, is alles_o=False)."""
    s0, flags, _ = korpus_lesen(pfad)
    if alles_o:
        flags = {m: f if "-O" in f.split() else "-O " + f for m, f in flags.items()}
    return Kern(c2_lauf(s0, flags))


def bss_liste():
    return bss_s(open(os.path.join(PLUS, "bss.s")).read())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--korpus", default=KORPUS)
    ap.add_argument("--binaer", help="guest-built kernel file: check the length model against it")
    ap.add_argument("--funktionen", action="store_true", help="also list the size of every C function")
    ap.add_argument("--stellen", choices=[k for k, _ in KANDIDATEN], help="list the sites of one candidate")
    a = ap.parse_args(argv)
    kern = kern_aus_korpus(a.korpus)
    z = zaehlen(kern_aus_korpus(a.korpus, alles_o=True), kern)
    bericht(kern, z, bss_liste(), a.funktionen, a.stellen)
    if a.binaer:
        b = open(a.binaer, "rb").read()
        ok, alle = kern.pruefen(b)
        n = kern.text + kern.data
        print("Modell gegen %s: %d von %d `call csv` an der berechneten Adresse; Text+Daten %d, Datei %d, Rest hinter %d %s" % (
            a.binaer, ok, alle, n, len(b), n, "nur Nullen" if not any(b[n:]) else "NICHT leer"))
        return 0 if ok == alle and not any(b[n:]) and (n + 511) // 512 * 512 == len(b) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
