#!/usr/bin/env python3
"""Plan 62 O4 A4: MEASURED cost of the shared `jp cret` (letter C of c2xkopt) from a cover run of the kernel built with profile `kopt`.

Inputs: the raw report of `cover report` of a load (tools/plus/kopt_profil.py lauf --last s1|bau --kernel KOPTKERNEL --arbeit DIR keeps it as
cover_<last>.txt in DIR), and the module texts of the kernel as built (host c2 with the letters of the profile, checked against the kernel file).
  * converted sites = the `jp cret` -> `jr L` replacements of the letter C (found by comparing the output with and without C; the instruction at the
    same index is the `jr`), their addresses come from the length model;
  * extra cycles = 6 x executions of those `jr` (jr 6 cycles, z8k_table.h) -- an executed converted `jr` is exactly one return that took the extra jump;
  * share = executions of converted `jr` / executions of `cret` (every C return runs `jp cret` or `ret`; `cret` is entered by every `jp cret`);
  * total kernel cycles = sum over all executed addresses of count x cycles of the instruction there.  The cycles come from the instruction table of
    the emulator (a5120emu core/primitives/z8000/z8k_table.h, non-segmented column) by mnemonic and operand kinds (register / immediate / @reg /
    address / indexed); shifts, multiply/divide, ldm and block moves count their base value, an instruction that matches no row counts 10 and is listed.

  python3 -I tools/plus/kopt_a4_messung.py RAW [RAW ...] --binaer KOPTKERNEL        (host only)
"""
import argparse
import difflib
import os
import re
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
import kopt_zaehlen as K  # noqa: E402
import hostc2  # noqa: E402
import kprofil  # noqa: E402

TABELLE = os.path.join(os.path.dirname(ROOT), "a5120emu", "core", "primitives", "z8000", "z8k_table.h")
ROW = re.compile(r'\{"(\w+)",\s*"[^"]*",\s*"[^"]*",\s*"([^"]*)",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)')
ART = {"RB": "R", "RW": "R", "RL": "R", "RQ": "R", "RP": "R", "IR": "IR", "DA": "DA", "X": "X", "IMB": "IM", "IMW": "IM", "IML": "IM", "IM8": "IM", "IM4": "IM",
       "N16": "IM", "BIT": "IM", "SHL": "IM", "SHR": "IM", "LDMN": "IM", "BA": "X", "BX": "X", "CC": "CC"}


def tabelle():
    """{(mnemonic, kinds): (taken, not taken)} of the first row of every key"""
    res = {}
    for z in open(TABELLE, encoding="utf-8"):
        m = ROW.search(z)
        if not m:
            continue
        mn, ops, ns, ans, pern = m.group(1), m.group(2), int(m.group(3)), int(m.group(6)), int(m.group(9))
        arten = tuple(ART.get(o.split(":")[0], "?") for o in ops.split(",")) if ops else ()
        res.setdefault((mn, arten), (ns, ans or ns, pern))
    return res


def art_des_operanden(o):
    if re.fullmatch(r"r[lh]?\d+|rr\d+|rq\d+|FP|SP", o):
        return "R"
    if o.startswith("#"):
        return "IM"
    if o.startswith("@"):
        return "IR"
    if re.search(r"\((r\d+|FP|SP)\)$", o):
        return "X"
    return "DA"


CONDITIONS = {"eq", "ne", "z", "nz", "c", "nc", "ult", "uge", "ugt", "ule", "lt", "ge", "gt", "le", "pl", "mi", "ov", "nov", "pe", "po"}


def zyklen(it, tab):
    """cycles (taken / non-segmented column of the table) of one instruction item (kopt_zaehlen) or None"""
    mn = it.mn.upper()
    ops = list(it.ops)
    if mn in ("JP", "JR", "RET"):
        if ops and ops[0] in CONDITIONS:
            ops = ops[1:]
        rest = tuple(art_des_operanden(o) for o in ops)
        if mn == "RET":
            keys = [("CC",)]
        elif mn == "JR":
            keys = [("CC", "?")]
        else:
            keys = [("CC",) + rest]
        for k in keys:
            if (mn, k) in tab:
                return tab[(mn, k)][0]
        return None
    if mn in ("CALR", "DJNZ"):
        keys = [("?",)] if mn == "CALR" else [("R", "?")]
        keys = [("RA12",)] if False else keys
        for k in keys:
            if (mn, k) in tab:
                return tab[(mn, k)][0]
        return None
    arten = tuple(art_des_operanden(o) for o in ops)
    if (mn, arten) in tab:
        c = tab[(mn, arten)]
        if mn == "LDM" and ops and ops[-1].startswith("#"):
            return c[0] + c[2] * int(ops[-1][1:].lstrip("%"), 16 if ops[-1].startswith("#%") else 10)
        return c[0]
    return None


def texte(buchstaben_je_modul, standard):
    s0, _fl, _o = K.korpus_lesen()
    res = {}
    for m, t in sorted(s0.items()):
        fl = buchstaben_je_modul.get(m, standard)
        with hostc2.sperre(), tempfile.TemporaryDirectory() as d:
            if hostc2.veraltet("c2xkopt"):
                hostc2.bauen("c2xkopt")
            ein, aus = os.path.join(d, "a.s0"), os.path.join(d, "a.s")
            open(ein, "w", encoding="latin-1").write(t)
            subprocess.run([hostc2.exe("c2xkopt")] + (["-x" + fl] if fl else []) + [ein, aus], check=True, timeout=60)
            res[m] = open(aus, encoding="latin-1").read()
    return res


def lesen(pfade):
    """{offset in segment 0 (system mode): count}"""
    z = {}
    for p in pfade:
        for ln in open(p):
            x = ln.split()
            if len(x) == 3 and x[1] == "S" and x[0].startswith("00:"):
                z[int(x[0][3:], 16)] = z.get(int(x[0][3:], 16), 0) + int(x[2])
    return z


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", nargs="+")
    ap.add_argument("--binaer", required=True, help="the kernel built with the profile (checks the length model)")
    ap.add_argument("--profil", default="kopt", help="profile of kprofil.PROFILE the kernel was built with (kopt0: no converted sites, total cycles only)")
    a = ap.parse_args(argv)
    letzte = kprofil.PROFILE[a.profil]
    mit = texte(letzte[2], letzte[1])
    alle_ohne_c = texte({m: letzte[2].get(m, letzte[1]).replace("C", "") for m in mit}, letzte[1].replace("C", ""))
    kern = K.Kern(mit)
    ok, alle = kern.pruefen(open(a.binaer, "rb").read())
    print("length model against %s: %d of %d `call csv`; text+data %d" % (a.binaer, ok, alle, kern.text + kern.data))
    zaehler = lesen(a.raw)
    tab = tabelle()
    # converted sites: instruction index in the text of the module
    umgesetzt = set()
    for m in kern.c:
        b = alle_ohne_c[m.name].splitlines()
        c = mit[m.name].splitlines()
        # item index = number of instruction lines before; recompute from the model: the n-th `jr L3xxxx` / replaced line
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
            if tag == "replace" and b[i1:i2] == ["jp\tcret"] and re.match(r"^jr\tL\d+$", c[j1]):
                lab = c[j1].split("\t")[1]
                # the instruction in the text: the jr that names this label and is the k-th such jr
                umgesetzt.add((m.name, lab, sum(1 for z in c[:j1] if z == c[j1])))
    adr_jr = []
    for m in kern.c:
        zaehlt = {}
        for it in m.items["text"]:
            if it.mn == "jr" and len(it.ops) == 1 and (m.name, it.ops[0], zaehlt.get(it.ops[0], 0)) in umgesetzt:
                adr_jr.append(kern.basis[m.name] + it.off)
            if it.mn == "jr" and len(it.ops) == 1:
                zaehlt[it.ops[0]] = zaehlt.get(it.ops[0], 0) + 1
    ausgefuehrt_jr = sum(zaehler.get(x, 0) for x in adr_jr)
    cret = [x for m in kern.module if m.name == "low" for x in [kern.basis["low"] + m.items["text"][m.marken["cret"]].off]][0]
    if not umgesetzt and not adr_jr:
        pass
    n_cret = zaehler.get(cret, 0)
    # total cycles
    gesamt, unbekannt, befehle = 0, {}, 0
    for m in kern.module:
        for it in m.items["text"]:
            n = zaehler.get(kern.basis[m.name] + it.off, 0)
            if not n:
                continue
            c = zyklen(it, tab)
            if c is None:
                unbekannt[(it.mn, tuple(art_des_operanden(o) for o in it.ops))] = unbekannt.get((it.mn, tuple(art_des_operanden(o) for o in it.ops)), 0) + n
                c = 10
            gesamt += n * c
            befehle += n
    print("converted sites: %d (%d addresses found), executions of the converted jr: %d" % (len(umgesetzt), len(adr_jr), ausgefuehrt_jr))
    print("executions of cret: %d  -> share of the returns that took the extra jr: %.2f%%" % (n_cret, 100.0 * ausgefuehrt_jr / n_cret if n_cret else 0))
    print("kernel instructions %d, estimated kernel cycles %d (table, mean %.2f cycles per instruction)" % (befehle, gesamt, gesamt / max(befehle, 1)))
    print("extra cycles of A4: %d = %.4f%% of the kernel cycles" % (6 * ausgefuehrt_jr, 100.0 * 6 * ausgefuehrt_jr / max(gesamt, 1)))
    if unbekannt:
        print("instructions without a table row (counted 10 cycles): %s" % sorted(unbekannt.items(), key=lambda x: -x[1])[:8])
    return 0


if __name__ == "__main__":
    sys.exit(main())
