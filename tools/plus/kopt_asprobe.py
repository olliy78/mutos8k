#!/usr/bin/env python3
"""Plan 62 O4 B2: probe whether the guest `as` accepts `calr` to a global label of ANOTHER procedure of the same module (what c2 would emit).

For some kernel modules (host c2 output of the corpus) every `call _f` whose target `_f` is defined in the same module and lies within
+-4000 bytes (exact length model of kopt_zaehlen.py; calr reaches 12-bit word displacements) is rewritten to `calr _f`; plus one call
beyond the range as a negative control.  The guest `as -u` assembles original and variant; the report lists the as messages and the
object headers (the text of the variant must be 2 bytes shorter per converted call; the file shrinks by 4 per call because the relocation entry of the call goes as well).

  python3 -I tools/plus/kopt_asprobe.py --arbeit DIR [--module alloc,sys4]        (exit 77 without the emulator)
"""
import argparse
import os
import re
import struct
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import kopt_zaehlen as K  # noqa: E402
import hostc2  # noqa: E402

REICHWEITE = 4000


def c2(text):
    with hostc2.sperre(), tempfile.TemporaryDirectory() as d:
        if hostc2.veraltet("c2xkopt"):
            hostc2.bauen("c2xkopt")
        ein, aus = os.path.join(d, "a.s0"), os.path.join(d, "a.s")
        open(ein, "w", encoding="latin-1").write(text)
        subprocess.run([hostc2.exe("c2xkopt"), ein, aus], check=True, timeout=60)
        return open(aus, encoding="latin-1").read()


def variante(text, mod, fern=False):
    """-> (text with calr, number of converted calls, number of calls beyond the range converted as control)"""
    m = K.Modul(mod, text)
    lokal = set(m.funktionen)
    zeilen = text.split("\n")
    # line number of every `call _f` in the text and its node in the module (same order)
    calls = [i for i, z in enumerate(zeilen) if re.match(r"^call\t_\w+$", z)]
    code = m.items["text"]
    knoten = [it for it in code if it.mn == "call" and it.ops[0].startswith("_")]
    assert len(calls) == len(knoten), (len(calls), len(knoten))
    n = nfern = 0
    for i, it in zip(calls, knoten):
        ziel = [f for f in lokal if f[:8] == it.ops[0][:8]]
        if not ziel:
            continue
        a, _b = m.funktionen[ziel[0]]
        d = code[a].off - (it.off + 2)
        if abs(d) <= REICHWEITE:
            zeilen[i] = zeilen[i].replace("call\t", "calr\t")
            n += 1
        elif fern and abs(d) > 4200 and not nfern:
            zeilen[i] = zeilen[i].replace("call\t", "calr\t")
            nfern += 1
    return "\n".join(zeilen), n, nfern


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arbeit", required=True)
    ap.add_argument("--module", default="alloc,sys4")
    a = ap.parse_args(argv)
    import gast_as
    s0, _fl, _o = K.korpus_lesen()
    quellen, befehle, rueck, plan = {}, [], [], []
    for mod in a.module.split(","):
        o = c2(s0[mod])
        v, n, _ = variante(o, mod)
        quellen[mod + "_o.s"], quellen[mod + "_r.s"] = o, v
        plan.append((mod, n, 0))
        for suf in ("o", "r"):
            befehle.append("cd /tmp;>asm.out;as -u /mnt/%s_%s.s >%s_%s.err 2>&1;cat asm.out >%s_%s.o;cd /mnt" % (mod, suf, mod, suf, mod, suf))
            rueck += ["%s_%s.o" % (mod, suf), "%s_%s.err" % (mod, suf)]
    # negative control: a call beyond the range
    mod = "sys4"
    o = c2(s0[mod])
    v, n, nf = variante(o, mod, fern=True)
    if nf:
        quellen["fern.s"] = v
        befehle.append("cd /tmp;>asm.out;as -u /mnt/fern.s >fern.err 2>&1;cat asm.out >fern.o;cd /mnt")
        rueck += ["fern.o", "fern.err"]
    r = gast_as.gast_befehle(os.path.join(os.path.abspath(a.arbeit), "gast"), quellen, befehle, rueck, frist=6_000_000_000)
    ok = True
    for mod, n, _ in plan:
        so, sr = r.get(mod + "_o.o"), r.get(mod + "_r.o")
        eo, er = (r.get(mod + "_o.err") or b"").decode("latin-1").strip(), (r.get(mod + "_r.err") or b"").decode("latin-1").strip()
        print("%s: %d calr; original object %s B (as: %r), variant %s B (as: %r), difference %s (expected %d)" % (
            mod, n, len(so) if so else None, eo[:80], len(sr) if sr else None, er[:200],
            len(so) - len(sr) if so and sr else None, 2 * n))
        ts = [struct.unpack(">8H", x[:16]) for x in (so, sr)] if so and sr else None
        if ts:
            print("   header (magic text data bss syms entry unused flag): original %s, variant %s -> text difference %d (expected %d), data equal %s" % (
                ts[0], ts[1], ts[0][1] - ts[1][1], 2 * n, ts[0][2] == ts[1][2]))
        ok = ok and bool(so and sr) and not er and bool(ts) and ts[0][1] - ts[1][1] == 2 * n and ts[0][2] == ts[1][2]
    if nf:
        er = (r.get("fern.err") or b"").decode("latin-1").strip()
        print("control (calr beyond the range, sys4): as says %r, object %s B" % (er[:200], len(r.get("fern.o") or b"")))
    print("B2 probe: %s" % ("as accepts calr to a label of another procedure, sizes as expected" if ok else "NOT as expected"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
