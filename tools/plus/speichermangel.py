#!/usr/bin/env python3
"""List all call sites of malloc/calloc/realloc/sbrk/brk in the MUTOS user-space sources (plan 53 B2a step 1).

Scans userspace/ (programs, toolchain, libc, userspace/ergaenzung), skipping build output (work, fertig, test),
the guest regression programs (kregress) and libc_alt (binary member lists).  Declarations (`char *malloc();`) and
comment-only lines are not sites.  Output: one line per site, `program<TAB>file:line<TAB>function<TAB>source text`.

  python3 -I tools/plus/speichermangel.py          # list
  python3 -I tools/plus/speichermangel.py --keys   # only file:line keys
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FUNCS = ("malloc", "calloc", "realloc", "sbrk", "brk")
SKIP_DIRS = {"work", "fertig", "test", "kregress", "libc_alt"}
EXT = (".c", ".y", ".h", ".s")
CALL = re.compile(r"(?<![\w.>])(%s)\s*\(" % "|".join(FUNCS))
DECL = re.compile(r"^\s*(extern\s+|static\s+)?(char|int|unsigned|struct\s+\w+|\w+_t)\s*\*?\s*(%s)\s*\(\s*\)\s*;" % "|".join(FUNCS))


# a function definition at column 0 (`malloc(nbytes)`), not a call
DEFN = re.compile(r"^(%s)\s*\(" % "|".join(FUNCS))


def program_of(rel):
    p = rel.split("/")
    if p[1] == "ergaenzung" and len(p) > 3:
        return "erg/" + p[2]
    return p[1]


def sites():
    out = []
    wurzeln = []
    for k in pfade.eintraege("userspace"):          # plan 66: userspace is an overlay of mutos-plus/ over mutos8000/ (component by component)
        if k in SKIP_DIRS:
            continue
        if k == "ergaenzung":
            wurzeln += [pfade.ort("userspace", k, e) for e in pfade.eintraege("userspace", k) if e not in SKIP_DIRS]
        else:
            wurzeln.append(pfade.ort("userspace", k))
    for d, dirs, files in (x for w in wurzeln for x in os.walk(w)):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for f in sorted(files):
            if not f.endswith(EXT):
                continue
            path = os.path.join(d, f)
            rel = pfade.logisch(path)
            incomment = False
            for n, line in enumerate(open(path, encoding="latin-1"), 1):
                code = line
                # crude comment stripping (K&R sources: no // comments)
                res = ""
                i = 0
                while i < len(code):
                    if incomment:
                        j = code.find("*/", i)
                        if j < 0:
                            i = len(code)
                        else:
                            incomment = False
                            i = j + 2
                    else:
                        j = code.find("/*", i)
                        if j < 0:
                            res += code[i:]
                            i = len(code)
                        else:
                            res += code[i:j]
                            incomment = True
                            i = j + 2
                if f.endswith(".s"):
                    res = res.split("!")[0]
                if DECL.match(res) or DEFN.match(res):
                    continue
                for m in CALL.finditer(res):
                    out.append((program_of(rel), "%s:%d" % (rel, n), m.group(1), line.strip()))
    return sorted(out)


def main():
    keys = "--keys" in sys.argv
    for prog, key, fn, text in sites():
        print(key if keys else "%s\t%s\t%s\t%s" % (prog, key, fn, text))


if __name__ == "__main__":
    main()
