#!/usr/bin/env python3
"""Plan 53 B2a step 3: tests for the checked memory requests of the programs (doc/plus/speichermangel.md).

  speichertest.py liste                      the cases
  speichertest.py lauf NAME... [--arbeit DIR] [--nur-fix]
                                              build the program TWICE in the guest (fixed = working tree, unfixed = the sources of
                                              commit BASE), each linked with tests/data/speichermangel/sbfail.s (a libc _sbrk that
                                              refuses to grow after K successful growths), run the case script in the guest and
                                              check the output: the fixed build must pass, the unfixed build must NOT (red/green).

A case: program (pipeline.PROGRAMME name or userspace/ergaenzung folder), K, script (sh, cwd /tmp, the program is $P), check(output) -> bool.
Exit 0 = every case red/green as required, 1 = not, 77 = emulator or disks missing.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import concurrent.futures
import os
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
for d in ("kernel", "userspace"):
    sys.path.insert(0, os.path.join(os.path.dirname(HIER), d))
import uspace as U       # noqa: E402
import pipeline as P     # noqa: E402

BASE = "2968174"         # the sources before step 3 (the unfixed variant)
STUB = os.path.join(WURZEL, "tests", "data", "speichermangel", "sbfail.s")
GUARD = os.path.join(WURZEL, "tests", "data", "speichermangel", "guard.c")
MSTUB = os.path.join(WURZEL, "tests", "data", "speichermangel", "mfail.c")
SKIP = 77


def _ok(*teile):
    return lambda o: all(t in o for t in teile)


# name -> case.  `src` = ("pipe", PROGRAMME name) | ("erg", folder).  Script lines run in /tmp; $P = the program file on /mnt.
FAELLE = {}


def fall(name, src, k, script, check, eingabe=None, flags="-O", guard=False, rot=True):
    """rot=False: the unfixed program shows no difference in the guest (documented per case); only the fixed one is asserted."""
    FAELLE[name] = dict(src=src, k=k, script=script, check=check, eingabe=eingabe or {}, flags=flags, guard=guard, rot=rot)


fall("dd", ("pipe", "dd"), 0, "$P bs=512 if=/dev/null of=/dev/null; echo rc=$?", _ok("not enough memory", "rc=1"))
fall("quot", ("erg", "quot"), None, "MFAILAT=2 $P /dev/rrk1 >/tmp/o 2>&1; echo rc=$?\ncat /tmp/o", _ok("quot: out of memory", "rc=1"))
fall("tsort", ("erg", "tsort"), None, "cat >/tmp/in <<E\na b\nE\nMFAILSZ=4 $P /tmp/in; echo rc=$?", _ok("too many items", "rc=1"))
fall("deroff", ("erg", "deroff"), None, "cat >/tmp/in <<E\n.so f\nE\nMFAILSZ=4 $P /tmp/in; echo rc=$?", _ok("Cannot allocate memory", "rc=1"))
fall("diff", ("erg", "diff"), None, "cat >/tmp/f <<E\nx\nE\nMFAILSZ=100 $P /tmp /tmp/f; echo rc=$?", _ok("files too big", "rc=2"))
fall("find", ("erg", "find"), 0, "$P /tmp -cpio /tmp/c; echo rc=$?", _ok("find: out of memory", "rc=1"))
fall("ed", ("pipe", "ed"), None, "cat >/tmp/in <<E\np\nE\nMFAILSZ=256 $P </tmp/in; echo rc=$?", _ok("?MEM?", "rc=1"))
fall("expr", ("erg", "expr"), None,
     "\n".join(["MFAILSZ=16 $P 1 + 2; echo rc=$?", "MFAILSZ=8 $P length abc; echo rc=$?", "MFAILSZ=8 $P index abc b; echo rc=$?",
                 "MFAILSZ=8 $P abc : a; echo rc=$?", "MFAILSZ=2 $P abc : '\\(a\\)'; echo rc=$?"]),
     lambda o: o.count("no space") == 5 and o.count("rc=2") == 5)
fall("lex", ("erg", "lex"), None, "cat >/tmp/t.l <<'E'\n%k 50\n%%\na ;\nE\nMFAILSZ=50 $P /tmp/t.l; echo rc=$?", _ok("Too little core for size classes"), flags="-DSMALL")
fall("adb", ("pipe", "adb"), 0,
     "cat >/tmp/i1 <<'E'\n0?x\n$q\nE\ncat >/tmp/i3 <<'E'\n$q\nE\nGUARDEXE=$P\nexport GUARDEXE\n"
     "$P $P </tmp/i1; echo rc=$?\n$P $P </tmp/i3; echo rc=$?",
     lambda o: o.count("not enough space for symbols") == 2 and o.count("rc=0") == 2 and "text corrupted" not in o, guard=True,
     rot=False)     # unfixed: the store through -1 lands on an unobserved address (measured: output and text equal), see doc/plus/speichermangel.md
fall("sh0", ("pipe", "sh"), 0, "$P -c 'cat /dev/null'; echo rc=$?", _ok("sh: no space", "rc=1"))
fall("sh1", ("pipe", "sh"), 1, "$P -c 'cat /dev/null; cat /dev/null'; echo rc=$?", _ok("no space"))


# ---------------------------------------------------------------- sources
def git_text(rel):
    r = subprocess.run(["git", "show", "%s:%s" % (BASE, rel)], cwd=WURZEL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return r.stdout.decode("latin-1") if r.returncode == 0 else None


def quellen(fa):
    """(modules {file: text} in link order, headers {name: bytes}, {file: repo path}) from the working tree."""
    art, n = fa["src"]
    if art == "pipe":
        _pl, _pf, q, h = P.info(n)
        dat, koepfe = P.quelle_lesen(q)
        pfad = pfade.ort(q)
        if not isinstance(dat, dict):
            dat = {os.path.basename(q): dat}
            rel = {os.path.basename(q): q}
        else:
            rel = {f: q + "/" + f for f in dat}
        for hd in h:
            koepfe[os.path.basename(hd)] = open(pfade.ort(hd), "rb").read()
        noopt = getattr(dat, "noopt", frozenset())
    else:
        import erg
        dat, koepfe = erg.quellen(n)
        if not isinstance(dat, dict):
            dat = {n + ".c": dat}
        rel = {f: "userspace/ergaenzung/%s/%s" % (n, f) for f in dat}
        noopt = frozenset()
    m = U.Module(dat)
    m.noopt = frozenset(noopt)
    return m, koepfe, rel


def varianten(name, k):
    fa = FAELLE[name]
    dat, koepfe, rel = quellen(fa)
    if k is None:       # malloc failures chosen at run time (MFAILAT / MFAILSZ, mfail.c)
        sname, stub = "mfail.c", open(MSTUB, encoding="latin-1").read()
        koepfe["libmalloc.h"] = open(pfade.ort("userspace", "libc", "malloc.c"), "rb").read()
    else:               # sbrk fails after the first k growths (sbfail.s)
        sname, stub = "sbfail.s", open(STUB, encoding="latin-1").read().replace("@K@", "%%%04X" % k)
    fix = U.Module(dat)
    fix.noopt = dat.noopt
    fix[sname] = stub
    if fa["guard"]:     # guard.c: exit() that reports a damaged program text (GUARDEXE)
        fix["guard.c"] = open(GUARD, encoding="latin-1").read()
    un = U.Module()
    un.noopt = dat.noopt
    for f, t in dat.items():
        alt = git_text(rel[f])
        un[f] = alt if alt is not None else t
    un[sname] = stub
    if fa["guard"]:
        un["guard.c"] = fix["guard.c"]
    if fix == un:
        raise SystemExit("%s: fixed and unfixed sources are equal (nothing to compare)" % name)
    return {"%s_f" % name[:7]: fix, "%s_u" % name[:7]: un}, koepfe


# ---------------------------------------------------------------- guest
def bauen(name, k, arbeit):
    v, koepfe = varianten(name, k)
    return U.gast_bauen(os.path.join(arbeit, "bau"), v, koepfe, flags=FAELLE[name]["flags"] + " -s", parallel=2)


def laufen(name, var, binar, arbeit):
    import gast_as
    fa = FAELLE[name]
    # the guest has no echo (and no mkdir): `; echo rc=$?` -> a here-document, files are made with `cat >f <<E`
    skript = fa["script"].replace("; echo rc=$?", "\ncat <<R\nrc=$?\nR").replace("$P", "/mnt/" + var)
    skript = "PATH=/bin:/usr/bin\nexport PATH\n" + skript + "\n"
    q = {var: binar, "t.sh": skript}
    for f, b in fa["eingabe"].items():
        q["e_" + f] = b
    bef = ["cd /tmp;sh /mnt/t.sh >/tmp/out 2>&1;cd /mnt"]
    r = gast_as.gast_befehle(os.path.join(arbeit, "lauf_" + var), q, bef, ["out"], frist=6_000_000_000, ausfuehrbar=(var,))
    return (r.get("out") or b"").decode("latin-1").replace("\r", "")


def lauf(name, arbeit, nur_fix=False, vorhandene=False):
    """-> (fixed ok, unfixed red, outputs, binary sizes)"""
    fa = FAELLE[name]
    # the built programs are kept in ARBEIT/bin; --vorhandene reuses them (the case script changed, the sources did not)
    pb = os.path.join(arbeit, "bin")
    vars_ = ["%s_f" % name[:7], "%s_u" % name[:7]]
    if vorhandene and all(os.path.isfile(os.path.join(pb, v)) for v in vars_):
        erg = {v: {"bin": open(os.path.join(pb, v), "rb").read(), "err": ""} for v in vars_}
    else:
        erg = bauen(name, fa["k"], arbeit)
        os.makedirs(pb, exist_ok=True)
        for v, r in erg.items():
            if r["bin"]:
                open(os.path.join(pb, v), "wb").write(r["bin"])
    res = {}
    for var, r in erg.items():
        if not r["bin"]:
            raise RuntimeError("%s: no binary: %s" % (var, r["err"][:300]))
        res[var] = (len(r["bin"]), None if (nur_fix and var.endswith("_u")) else laufen(name, var, r["bin"], arbeit))
    f, u = "%s_f" % name[:7], "%s_u" % name[:7]
    gruen = fa["check"](res[f][1])
    rot = None if res[u][1] is None else not fa["check"](res[u][1])
    return gruen, rot, {f: res[f][1], u: res[u][1]}, {f: res[f][0], u: res[u][0]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["liste", "lauf"])
    ap.add_argument("namen", nargs="*")
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "speichertest"))
    ap.add_argument("--nur-fix", action="store_true")
    ap.add_argument("--vorhandene", action="store_true", help="reuse the programs built by an earlier run in ARBEIT/NAME/bin")
    ap.add_argument("--parallel", type=int, default=2, help="programs at the same time (each has two builds in parallel)")
    a = ap.parse_args(argv)
    if a.cmd == "liste":
        for n, fa in FAELLE.items():
            print("%-8s %s %s" % (n, fa["src"], "malloc fails at run time (mfail.c)" if fa["k"] is None else "sbrk fails after %d growths" % fa["k"]))
        return 0
    namen = a.namen or list(FAELLE)
    try:
        U.pruefe()
    except U.Fehlt as e:
        print("skipped: %s missing" % e)
        return SKIP
    rc = 0

    def eins(n):
        try:
            return n, lauf(n, os.path.join(os.path.abspath(a.arbeit), n), a.nur_fix, a.vorhandene)
        except Exception as e:       # one case must not stop the others
            return n, (False, None, {"error": str(e)}, {})
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.parallel) as ex:
        ergs = list(ex.map(eins, namen))
    for n, (g, r, outs, gr) in ergs:
        print("%-8s fixed %s, unfixed %s; sizes %s" % (n, "GREEN" if g else "FAIL", {None: "not run", True: "RED", False: "NOT RED"}[r], gr))
        for k, v in outs.items():
            print("  --- %s output:\n%s" % (k, (v or "").rstrip()))
        rc = rc or (0 if g and (r in (True, None) or not FAELLE[n]["rot"]) else 1)
    return rc


if __name__ == "__main__":
    sys.exit(main())
