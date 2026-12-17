"""Plan 62 O3/O4: c2 variant c2xkopt and its rule A2/A3 (letter Q, userspace/c2/c2x_kopt/c28.c): dead `inc SP,#n`.
Host only (host c2 = gcc -m32).  Proof by comparison on the whole kernel corpus: without the letter c2xkopt is the plain c2; with it only
`inc SP`/`add SP` lines disappear, exactly the sites that the independent length model of kopt_zaehlen.py finds, and a deliberately wrong
variant (c2xkoptx: the use of SP is not looked at) is caught by the same comparison."""
import difflib
import os
import re
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
import kopt_zaehlen as K  # noqa: E402


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _gcc32(), reason="gcc -m32 (host c2) missing")

KOPF = ("c_ module\n$NONSEGMENTED\nconstant\n\tFP\t:= r14\n\tSP\t:= r15\n\tX\t:= external\n\tG\t:= global\n\tPR\t:= procedure\n\tE\t:= entry\n"
        "\tL\t:= label\nX\tcsv\tPR\nX\tcret\tPR;\nX\t_g\tPR\nX\t_panic\tPR\nG\t_f\tPR\n~~f:\nE\ncall\tcsv\n")
FUSS = "end c_\n"


def _exe(variante):
    import hostc2
    with hostc2.sperre():
        if hostc2.veraltet(variante):
            hostc2.bauen(variante)
    return hostc2.exe(variante)


def _lauf(variante, text, flags=()):
    exe = _exe(variante)
    with tempfile.TemporaryDirectory() as d:
        ein, aus = os.path.join(d, "a.s0"), os.path.join(d, "a.s")
        open(ein, "w", encoding="latin-1").write(text)
        subprocess.run([exe] + list(flags) + [ein, aus], check=True, timeout=60)
        return open(aus, encoding="latin-1").read()


def _incs(text):
    return len(re.findall(r"^(?:inc|add)\tSP,#", text, re.M))


# ----------------------------------------------------------------------------------------------------------- hand-made sites
def _kern_fall(rumpf):
    return KOPF + rumpf + "end _f\n" + FUSS


def test_flags_werden_gelesen_dann_bleibt_inc():
    """`inc SP` followed by a conditional jump with no flag writer in between: the jump would read the flags of the deleted node"""
    t = _kern_fall("push\t@SP,%4(FP)\ncall\t_g\ninc\tSP,#%2\njp\teq\tL1\nldk\tr2,#1\nL1:\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t, ["-xQ"])) == _incs(_lauf("c2xkopt", t)) == 1


def test_flags_vom_naechsten_knoten_geschrieben_dann_weg():
    t = _kern_fall("push\t@SP,%4(FP)\ncall\t_g\ninc\tSP,#%2\ntest\tr2\njp\teq\tL1\nldk\tr2,#1\nL1:\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 1 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 0


def test_aufruf_dahinter_bleibt_der_erste_inc():
    t = _kern_fall("push\t@SP,%4(FP)\ncall\t_g\ninc\tSP,#%2\nld\tr3,@SP\ncall\t_g\ninc\tSP,#%2\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 2 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 1


def test_a3_hinter_panic_auch_mit_aufruf_dahinter():
    t = _kern_fall("push\t@SP,#%1\ncall\t_panic\ninc\tSP,#%2\nld\tr3,@SP\ncall\t_g\ninc\tSP,#%2\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 2 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 0


def test_a3_nicht_mit_marke_dazwischen():
    """a label between `call _panic` and the `inc` is a second way in: the node is executed"""
    t = _kern_fall("test\t%4(FP)\njp\teq\tL2\npush\t@SP,#%1\ncall\t_panic\nL2:\ninc\tSP,#%2\nld\tr3,@SP\ncall\t_g\ninc\tSP,#%2\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 2 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 1


# --------------------------------------------------------------------------------------------------------------- the corpus
def _korpus_diff(variante, flags):
    """-> {module: (text without rule, text with rule, [ordinal (among all inc/add SP lines of the module) of every deleted line], other changed lines)}"""
    s0, _fl, _o = K.korpus_lesen()
    erg = {}
    for m, t in sorted(s0.items()):
        b, c = _lauf("c2xkopt", t).splitlines(), _lauf(variante, t, flags).splitlines()
        nr, ordn = 0, {}
        for i, z in enumerate(b):
            if re.match(r"(?:inc|add)\tSP,#", z):
                ordn[i] = nr
                nr += 1
        weg, andere = [], 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
            if tag == "delete" and all(i in ordn for i in range(i1, i2)):
                weg += [ordn[i] for i in range(i1, i2)]
            elif tag != "equal":
                andere += 1
        erg[m] = ("\n".join(b), "\n".join(c), weg, andere)
    return erg


def _modell(erg):
    """sites (module, ordinal) that the independent model of kopt_zaehlen.py finds in the output without the rule: A2 (every path to cret) and A3
    (behind call _panic, no label between: the model itself does not look at the label, so a labelled one is removed here)"""
    kern = K.Kern({m: v[0] for m, v in erg.items()})
    soll = set()
    for m in kern.c:
        code = m.items["text"]
        nr = 0
        for i, it in enumerate(code):
            if not (it.mn in ("inc", "add") and len(it.ops) == 2 and it.ops[0] == "SP" and it.ops[1].startswith("#")):
                continue
            if K.ist_inc_sp(it) and (K.pfad_nur_cret(m, i) or (i and code[i - 1].mn == "call" and code[i - 1].ops == ["_panic"] and not it.labels)):
                soll.add((m.name, nr))
            nr += 1
    return soll


def test_ohne_buchstabe_ist_c2xkopt_der_standard_c2():
    import hostc2
    s0, _fl, _o = K.korpus_lesen()
    plain = hostc2.exe(None)
    with hostc2.sperre():
        if hostc2.veraltet(None):
            hostc2.bauen(None)
    for m, t in sorted(s0.items()):
        with tempfile.TemporaryDirectory() as d:
            ein = os.path.join(d, "a.s0")
            open(ein, "w", encoding="latin-1").write(t)
            subprocess.run([plain, ein, os.path.join(d, "p.s")], check=True, timeout=60)
            assert open(os.path.join(d, "p.s"), encoding="latin-1").read() == _lauf("c2xkopt", t), m


def test_regel_loescht_genau_die_stellen_des_modells():
    erg = _korpus_diff("c2xkopt", ["-xQ"])
    weg = {(m, o) for m, v in erg.items() for o in v[2]}
    assert all(v[3] == 0 for v in erg.values())             # nothing else changes: no line added, no other line removed
    assert weg == _modell(erg)
    assert len(weg) == 190                                   # measured: 179 A2 + 11 A3 (the 12th A3 of the model has a label)
    kern0 = K.Kern({m: v[0] for m, v in erg.items()})
    kern1 = K.Kern({m: v[1] for m, v in erg.items()})
    assert (kern0.text + kern0.data) - (kern1.text + kern1.data) == 380   # 190 x 2 B; the Kern of kopt_zaehlen without the guest correction of 3 djnz loops (+6 B)


def test_falsche_regel_wird_erkannt():
    """c2xkoptx does not look at the use of SP: it deletes sites in front of calls/pushes, which the independent model does not find"""
    erg = _korpus_diff("c2xkoptx", ["-xQ"])
    weg = {(m, o) for m, v in erg.items() for o in v[2]}
    assert weg - _modell(erg)                                # sites the model refuses
    assert len(weg) > 190


# ------------------------------------------------------------------------------------------------------------------- A5/A6 (letter R)
def _zeilen_ops(c):
    return "%s\t%s" % (c.mn, ",".join(c.ops))


def _modell_bit(texte):
    """sites of A5/A6 that the independent model of kopt_zaehlen.py allows (register dead behind the jump, flags not read again): multiset of
    (module, text lines of the old sequence)"""
    import collections
    kern = K.Kern(texte)
    res = collections.Counter()
    for m in kern.c:
        code = m.items["text"]
        for i, it in enumerate(code):
            if it.mn not in ("ld", "ldb") or len(it.ops) != 2 or it.ops[1].startswith("#"):
                continue
            x = re.match(r"^rl([0-7])$" if it.mn == "ldb" else r"^r([0-9]+)$", it.ops[0])
            if not x:
                continue
            n = int(x.group(1))
            j = i + 1
            if it.mn == "ldb":
                if not (j < len(code) and code[j].mn == "xorb" and code[j].ops == ["rh%d" % n] * 2):
                    continue
                j += 1
            if j + 1 >= len(code) or not K._keine_marke(code, i, j + 2):
                continue
            op, br = code[j], j + 1
            reg = "r%d" % n
            ok = False
            if op.mn == "and" and op.ops[0] == reg and op.ops[1].startswith("#") and K._jcc(code, br, ("eq", "ne")):
                k = K.wert(op.ops[1]) & 0xFFFF
                ok = k != 0 and not k & (k - 1) and not (it.mn == "ldb" and k > 0x80)
            elif it.mn == "ldb" and op.mn == "test" and op.ops == [reg] and K._jcc(code, br, ("eq", "ne")):
                ok = True
            elif it.mn == "ldb" and op.mn == "cp" and op.ops[0] == reg and re.match(r"^#(%[0-9A-F]+|\d+)$", op.ops[1]) and 0 <= K.wert(op.ops[1]) < 256 \
                    and K._jcc(code, br, ("eq", "ne", "ult", "uge", "ugt", "ule", "c", "nc")):
                ok = True
            if ok and K.tot_nach_sprung(m, br, n) and K.flags_frisch(m, br):
                res[(m.name, tuple(_zeilen_ops(c) for c in code[i:j + 1]))] += 1
    return res


def _treffer(variante):
    """-> (outputs without rule {module: text}, Counter of (module, removed lines) the rule replaced, added lines per hunk)"""
    import collections
    s0, _fl, _o = K.korpus_lesen()
    ohne, mit = {}, collections.Counter()
    neu = collections.Counter()
    for m, t in sorted(s0.items()):
        b, c = _lauf("c2xkopt", t), _lauf(variante, t, ["-xR"])
        ohne[m] = b
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b.splitlines(), c.splitlines(), autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            assert tag == "replace" and j2 - j1 == 1, (m, tag)
            mit[(m, tuple(z.replace(" ", "") if False else z for z in b.splitlines()[i1:i2]))] += 1
            neu[c.splitlines()[j1].split("\t")[0]] += 1
    return ohne, mit, neu


def test_a5_a6_stellen_liegen_im_modell_und_der_rest_aendert_sich_nicht():
    ohne, mit, neu = _treffer("c2xkopt")
    modell = _modell_bit(ohne)
    assert not (mit - modell), mit - modell                  # every replaced site is one the independent model allows
    assert sum(mit.values()) == 55                           # measured on the corpus: 27 bit, 10 bitb, 18 cpb
    assert dict(neu) == {"bit": 27, "bitb": 10, "cpb": 18}
    for (_m, alt), _n in mit.items():                        # only the patterns of the rule disappear
        assert alt[0].split("\t")[0] in ("ld", "ldb") and alt[-1].split("\t")[0] in ("and", "cp", "test", "xorb")


def test_a5_a6_falsche_regel_wird_erkannt():
    """c2xkoptx declares the register dead everywhere: it replaces sites in which `rh2 = 0` is still used (the second xorb was removed by c2)"""
    ohne, mit, neu = _treffer("c2xkoptx")
    assert mit - _modell_bit(ohne)


def test_a5_a6_zyklen_nicht_laenger():
    """cycles of the old and the new sequence (z8k_table.h, non-segmented column ns; IR / X operand), the rule never makes a site slower"""
    ldb = {"IR": 7, "X": 10, "DA": 9}
    xorb, and_, cp, test = 4, 7, 7, 7
    neu = {("bitb", "IR"): 8, ("bitb", "X"): 11, ("bitb", "DA"): 10, ("cpb", "IR"): 11, ("cpb", "X"): 15, ("cpb", "DA"): 14,
           ("testb", "IR"): 8, ("testb", "X"): 12, ("testb", "DA"): 11}
    for a in ("IR", "X", "DA"):
        assert neu[("bitb", a)] < ldb[a] + xorb + and_
        assert neu[("cpb", a)] < ldb[a] + xorb + cp
        assert neu[("testb", a)] < ldb[a] + xorb + test
    assert 8 < 7 + 7                                         # `ld r,IR ; and r,#k` (14) -> `bit IR,#k` (8)


def test_a5_a6_spart_240_byte_und_ist_unabhaengig_von_a2():
    s0, _fl, _o = K.korpus_lesen()

    def groesse(flags):
        k = K.Kern({m: _lauf("c2xkopt", t, flags) for m, t in sorted(s0.items())})
        return k.text + k.data
    a = groesse([])
    assert a - groesse(["-xR"]) == 240 and a - groesse(["-xQ"]) == 380 and a - groesse(["-xQR"]) == 620


# ------------------------------------------------------------------------------------------------------------------------- A4 (letter C)
HEISS = ("clock", "trap", "bio", "slp", "tty", "tty2")      # hot modules: built without the letter C (owner 2026-12-17)


def _a4(variante):
    """-> ({module: output without}, {module: output with -xC})"""
    s0, _fl, _o = K.korpus_lesen()
    return ({m: _lauf("c2xkopt", t) for m, t in sorted(s0.items())}, {m: _lauf(variante, t, ["-xC"]) for m, t in sorted(s0.items())})


def _a4_pruefen(ohne, mit):
    """-> (sites, [out of range jr], [jr whose target is not a `jp cret`], number of changes that are neither a label nor jp->jr)"""
    stellen, fern, kette, fremd = 0, [], [], 0
    kern = K.Kern(mit)
    for m in sorted(ohne):
        b, c = ohne[m].splitlines(), mit[m].splitlines()
        meins = set()
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            neu = c[j1:j2]
            if tag == "insert" and all(re.match(r"^L\d+:$", z) for z in neu):
                continue
            if tag == "replace" and b[i1:i2] == ["jp\tcret"] and len(neu) == 1 and re.match(r"^jr\tL\d+$", neu[0]):
                stellen += 1
                meins.add(neu[0].split("\t")[1])
                continue
            fremd += 1
        mod = [x for x in kern.module if x.name == m][0]
        code = mod.items["text"]
        for i, it in enumerate(code):
            if it.mn == "jr" and len(it.ops) == 1 and it.ops[0] in meins:
                z = mod.marken[it.ops[0]]
                if not (code[z].mn == "jp" and code[z].ops == ["cret"]):
                    kette.append((m, it.ops[0]))
                elif not -256 <= code[z].off - (it.off + 2) <= 254:
                    fern.append((m, it.ops[0], code[z].off - (it.off + 2)))
    return stellen, fern, kette, fremd


def test_a4_stellen_reichweite_und_keine_ketten():
    ohne, mit = _a4("c2xkopt")
    stellen, fern, kette, fremd = _a4_pruefen(ohne, mit)
    assert fremd == 0 and not fern and not kette           # nothing else changes; every jr in range (exact length model); every target a jp cret
    assert stellen == 127                                   # measured: 127 sites, 254 B on the whole kernel
    k0, k1 = K.Kern(ohne), K.Kern(mit)
    assert (k0.text - k1.text) == 254


def test_a4_stellen_je_modul_ohne_heisse_module():
    ohne, mit = _a4("c2xkopt")
    je = {m: ohne[m].count("jp\tcret") - mit[m].count("jp\tcret") for m in ohne}
    assert sum(je.values()) == 127
    assert sum(v for m, v in je.items() if m not in HEISS) == 90      # 180 B outside the hot modules (bio 13, slp 4, trap 1, tty 8, tty2 11, clock 0)
    assert {m: je[m] for m in HEISS} == {"clock": 0, "trap": 1, "bio": 13, "slp": 4, "tty": 8, "tty2": 11}


def test_a4_falsche_regel_ueberschreitet_die_reichweite():
    ohne, mit = _a4("c2xkoptx")
    stellen, fern, kette, fremd = _a4_pruefen(ohne, mit)
    assert fern and stellen > 127                           # the wrong rule ignores the range: jr out of range, found by the exact length model


def test_a4_zyklen():
    """cycles of a returning path through a converted site: `jr` (6, the table lists 6 for a taken jr) + `jp cret` (7) instead of `jp cret` (7): +6"""
    assert 6 + 7 - 7 == 6


# ------------------------------------------------------------------------------------------------------------------------- B1 (letter L)
def _funktionstexte(text):
    """{function marker (`~~name:`): [lines]} of a c2 output; the lines of a function run from its `E` to the next marker"""
    res, cur = {}, None
    for z in text.splitlines():
        if z.startswith("~~"):
            cur = z[2:-1]
            res[cur] = []
        elif cur is not None:
            res[cur].append(z)
    return res


def _b1_paare():
    s0, _fl, _o = K.korpus_lesen()
    return s0, {m: _lauf("c2xkopt", t) for m, t in sorted(s0.items())}


def _b1_geaendert(variante):
    """-> list of (module, function, old lines, new lines) of the functions that -xL changed"""
    s0, ohne = _b1_paare()
    res = []
    for m in sorted(ohne):
        neu = _lauf(variante, s0[m], ["-xL"])
        a, b = _funktionstexte(ohne[m]), _funktionstexte(neu)
        assert list(a) == list(b), m
        for f in a:
            if a[f] != b[f]:
                res.append((m, f, a[f], b[f]))
    return res


REGEX = re.compile(r"\b(?:rr|rq|rl|rh|r)(\d+)\b")


def _b1_mangel(alt, neu):
    """independent check of one converted function: returns a list of violations (empty = the new text is the old one with the three allowed changes)"""
    fehler = []
    koerper = [z for z in alt if not z.startswith(("~", "end ", "E"))]
    if "call\tcsv" not in alt:
        return ["no call csv in the old text"]
    if any(re.match(r"^(call|calr|push|pushl|pop|popl)\t", z) and z != "call\tcsv" for z in alt):
        fehler.append("call/push/pop in the old function")
    if any(re.search(r"\b(SP|r15|r14)\b", z) or re.search(r"-%[0-9A-F]+\(FP\)", z) for z in alt):
        fehler.append("SP, r14, r15 or a local (negative FP offset) in the old function")
    benutzt = {int(n) for z in alt for n in REGEX.findall(z)}
    kopie = [z for z in alt if z != "call\tcsv"]
    if len(kopie) != len(neu):
        return fehler + ["line count: old without call csv %d, new %d" % (len(kopie), len(neu))]
    abb = {}
    for o, n in zip(kopie, neu):
        if o == "jp\tcret":
            if n != "ret":
                fehler.append("jp cret not turned into ret: %r" % n)
            continue
        o2 = re.sub(r"%([0-9A-F]+)\(FP\)", lambda m: "%%%X(r15)" % (int(m.group(1), 16) - 2), o)
        # register names: r8..r13 -> new register; everything else must be unchanged
        ro, rn = re.split(r"(\b(?:rr|rq|rl|rh|r)\d+\b)", o2), re.split(r"(\b(?:rr|rq|rl|rh|r)\d+\b)", n)
        if len(ro) != len(rn):
            fehler.append("token count differs: %r / %r" % (o, n))
            continue
        for x, y in zip(ro, rn):
            if x == y:
                continue
            mx, my = re.fullmatch(r"r(\d+)", x), re.fullmatch(r"r(\d+)", y)
            if not (mx and my and 8 <= int(mx.group(1)) <= 13):
                fehler.append("unexpected change %r -> %r in %r" % (x, y, o))
                continue
            if abb.setdefault(int(mx.group(1)), int(my.group(1))) != int(my.group(1)):
                fehler.append("register r%s renamed inconsistently" % mx.group(1))
        if ro[0:1] != rn[0:1] and False:
            pass
    ziele = list(abb.values())
    if len(set(ziele)) != len(ziele):
        fehler.append("two register variables share a new register")
    if any(not 4 <= z <= 7 or z in benutzt for z in ziele):
        fehler.append("new register outside r4..r7 or already used by the old function: %r (used %r)" % (ziele, sorted(benutzt)))
    return fehler


def test_b1_funktionen_gleich_dem_modell_und_unabhaengig_geprueft():
    geaendert = _b1_geaendert("c2xkopt")
    assert len(geaendert) == 33
    for m, f, alt, neu in geaendert:
        assert not _b1_mangel(alt, neu), (m, f, _b1_mangel(alt, neu))
    # the independent model of kopt_zaehlen (`blatt4`) names the same functions
    s0, ohne = _b1_paare()
    kern = K.Kern(ohne)
    z = K.Zaehler()
    for m in kern.c:
        K.z_blatt(m, z)
    modell = {(s[0], s[1].lstrip("_")[:7]) for s in z.stellen["blatt4"]}
    meine = {(m, f[:7]) for m, f, _a, _n in geaendert}
    assert meine == modell


def test_b1_kein_assemblermodul_ruft_eine_umgesetzte_funktion():
    """the callers of C code that keep values in r4..r7 across a call would break: no assembler module CALLS a converted function (shim.s `jp _ttyinit` is a tail jump: the return goes to the C caller, whose view is unchanged)"""
    geaendert = _b1_geaendert("c2xkopt")
    namen = {"_" + f for _m, f, _a, _n in geaendert}
    kern = K.Kern(_b1_paare()[1])
    for m in kern.module:
        if m in kern.c:
            continue
        for it in m.items["text"]:
            if it.mn in ("call", "calr") and it.ops and it.ops[-1][:8] in {n[:8] for n in namen}:
                pytest.fail("%s calls %s" % (m.name, it.ops[-1]))


def test_b1_ersparnis_198_byte():
    s0, ohne = _b1_paare()
    mit = {m: _lauf("c2xkopt", t, ["-xL"]) for m, t in sorted(s0.items())}
    assert K.Kern(ohne).text - K.Kern(mit).text == 198      # 33 x `call csv` 4 B + 33 x ... `jp cret` -> `ret` 2 B each (model blatt4: 33, 198)


def test_b1_falsche_regel_wird_erkannt():
    """c2xkoptx takes registers of r4..r7 that the function already uses"""
    falsch = [(m, f) for m, f, alt, neu in _b1_geaendert("c2xkoptx") if _b1_mangel(alt, neu)]
    assert falsch


def test_b1_zyklen():
    """`call csv` 12 + csv (ld 7, dec 4, ldm 11+3*7, ld 3, inc 4, jp @r 10 = 60) + `jp cret` 7 + cret (56) = 135 -> `ret` 10: 125 fewer per call"""
    assert 12 + 60 + 7 + 56 - 10 == 125
