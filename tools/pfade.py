"""Where things are (plan 66): logical paths -> physical paths in the repo; stdlib only.

The tools were written for two worktrees, one per branch, and address sources with LOGICAL paths relative to the repo root:
`userspace/dd/dd.c`, `kernel/c/slp.c`, `kernel/plus/low.s`, `disks/gebaut`, `mutos_io/cpa`, `versuche/plus_cpa` ...
Since plan 66 both systems live side by side in one tree:

  mutos8000/   the original, byte-identical reconstruction (kernel, mutos_io, userspace, disks, versuche)
  mutos-plus/  the further development: ONLY the components it changes or adds
  em1024mmu/   the EM1024 board with mapper (hardware)
  tools/ tests/ doc/ original/   shared

`ort()` maps a logical path to the physical one for the SYSTEM of the process (env MUTOS_SYSTEM = mutos8000 | plus,
default mutos8000).  For `plus` a component of mutos-plus/ hides the one of mutos8000/ (component = userspace/NAME,
userspace/ergaenzung/NAME, kernel/c, kernel/h, kernel/conf); everything plus does not change is read from mutos8000/.
The way is one-way: nothing in mutos8000/ refers to mutos-plus/ (tests/test_pfade.py).
Work directories (`userspace/NAME/work...`) of components plus takes from mutos8000/ go to mutos-plus/arbeit/ (not committed),
their checked-in plus builds (`fertig/`) to mutos-plus/userspace/..., so a plus build never writes into mutos8000/.

  ort(*teile, system=None)        -> str   physical path (absolute)
  pfad(*teile, system=None)       -> Path  the same as pathlib.Path
  logisch(physisch)               -> str   physical path -> logical path (inverse, for messages and keys)
  eintraege(*teile, system=None)  -> [str] names in a logical directory, overlay of both trees for plus
  system()                        -> str   the system of the process
"""
import os
import pathlib
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYSTEME = ("mutos8000", "plus")
M8K = "mutos8000"
PLUS = "mutos-plus"
MMU = "em1024mmu"

# False: identity (the state before the move, plan 66 step U2); True: the split tree (step U3 on)
TEILUNG = True

# system-specific top directories (logical): everything else (tools, tests, doc, original, ...) is shared
_SYSTEMORDNER = ("kernel", "mutos_io", "userspace", "disks", "versuche")
# components of plus that have no counterpart in the original (independent of the system of the process)
_NUR_PLUS = {
    "kernel/plus": PLUS + "/kernel/asm",
    "mutos_io/cpa": PLUS + "/mutos_io",
    "userspace/kregress": PLUS + "/userspace/kregress",
    "userspace/libm": PLUS + "/userspace/libm",
    "userspace/ergaenzung_abnahme": PLUS + "/userspace/ergaenzung_abnahme",
    "versuche/plus_em1024": MMU + "/versuche",
    "doc/plus/mmu_studie.md": MMU + "/doc/mmu_studie.md",
    "doc/plus/em1024_schaltung.md": MMU + "/doc/em1024_schaltung.md",
    "doc/plus/em_steuerkarte_bauteile.md": MMU + "/doc/em_steuerkarte_bauteile.md",
    "doc/plus": PLUS + "/doc",
}
_PLUS_KERNEL = ("kernel/c", "kernel/h", "kernel/conf")
_UEBERLAGERT = ("userspace", "userspace/ergaenzung")     # overlay roots: no single physical directory for plus


def _vorgabe():
    """Without MUTOS_SYSTEM: plus when the started script belongs to plus (tools/plus/, mutos-plus/, em1024mmu/), so that
    `python3 -I tools/plus/kregress.py ...` never works on the original sources by accident; mutos8000 otherwise."""
    start = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    rel = os.path.relpath(start, REPO).replace(os.sep, "/") if start else ".."
    return "plus" if rel.startswith(("tools/plus/", PLUS + "/", MMU + "/")) else M8K


def system():
    s = os.environ.get("MUTOS_SYSTEM") or _vorgabe()
    if s not in SYSTEME:
        raise ValueError("MUTOS_SYSTEM=%r: expected one of %s" % (s, ", ".join(SYSTEME)))
    return s


def _norm(teile):
    r = "/".join(str(t) for t in teile).replace(os.sep, "/")
    if os.path.isabs(r):
        rel = os.path.relpath(r, REPO).replace(os.sep, "/")
        if rel.startswith(".."):
            raise ValueError("not inside the repo: %s" % r)
        r = rel
    parts = [p for p in r.split("/") if p not in ("", ".")]
    return "/".join(parts)


def _komponente(rel):
    """userspace path -> (component, rest) with component = userspace/NAME or userspace/ergaenzung/NAME."""
    p = rel.split("/")
    n = 3 if len(p) >= 3 and p[1] == "ergaenzung" else 2
    return "/".join(p[:n]), "/".join(p[n:])


def _ist_komponente(phys):
    """A directory of mutos-plus/ is a component (plus has its own sources) when it holds anything but work directories and
    `fertig/` (the plus build of a program whose source plus takes unchanged from mutos8000/, e.g. ergaenzung/yacc)."""
    try:
        return any(not (n.startswith("work") or n == "fertig") for n in os.listdir(os.path.join(REPO, phys)))
    except OSError:
        return False


def _abbilden(rel, s):
    if not TEILUNG or not rel:
        return rel
    top = rel.split("/")[0]
    for alt, neu in _NUR_PLUS.items():
        if rel == alt or rel.startswith(alt + "/"):
            return neu + rel[len(alt):]
    if rel.startswith("versuche/plus_"):
        return PLUS + "/versuche/" + rel[len("versuche/plus_"):]
    if top not in _SYSTEMORDNER:
        return rel
    if s == "plus":
        if any(rel == k or rel.startswith(k + "/") for k in _PLUS_KERNEL):
            return PLUS + "/" + rel
        if top == "disks" and not (rel == "disks/original" or rel.startswith("disks/original/")):
            return PLUS + "/" + rel
        if top == "userspace":
            if rel in _UEBERLAGERT:
                raise ValueError("%s is an overlay of two trees for plus: use pfade.eintraege() or name the component" % rel)
            komp, rest = _komponente(rel)
            if _ist_komponente(PLUS + "/" + komp):
                return PLUS + "/" + rel
            if rest.split("/")[0].startswith("work"):
                return PLUS + "/arbeit/" + rel
            if rest.split("/")[0] == "fertig":
                return PLUS + "/" + rel
    return M8K + "/" + rel


def ort(*teile, system=None):
    """Logical path (pieces or one relative string; an absolute path inside the repo counts as logical) -> absolute physical path."""
    rel = _abbilden(_norm(teile), system or globals()["system"]())
    return os.path.join(REPO, *rel.split("/")) if rel else REPO


def pfad(*teile, system=None):
    return pathlib.Path(ort(*teile, system=system))


def logisch(physisch):
    """Physical path (absolute or relative to the repo) -> logical path, the inverse of ort() for messages and keys."""
    rel = _norm([physisch])
    if not TEILUNG:
        return rel
    for alt, neu in sorted(_NUR_PLUS.items(), key=lambda kv: -len(kv[1])):
        if rel == neu or rel.startswith(neu + "/"):
            return alt + rel[len(neu):]
    if rel.startswith(PLUS + "/versuche/"):
        return "versuche/plus_" + rel[len(PLUS + "/versuche/"):]
    for vor in (PLUS + "/arbeit/", PLUS + "/", M8K + "/"):
        if rel.startswith(vor):
            return rel[len(vor):]
    return rel


def _hat_inhalt(d):
    """A file, or a directory with anything but work directories in it."""
    return not os.path.isdir(d) or any(not n.startswith("work") for n in os.listdir(d))


def eintraege(*teile, system=None):
    """Sorted names in the logical directory; for plus the union of mutos-plus/ and mutos8000/ (an overlay root
    such as `userspace` or `userspace/ergaenzung`, or any other directory)."""
    rel = _norm(teile)
    s = system or globals()["system"]()
    if not TEILUNG:
        orte = [rel]
    elif s == "plus" and rel in _UEBERLAGERT:
        orte = [PLUS + "/" + rel, M8K + "/" + rel]
    else:
        orte = [_abbilden(rel, s)]
    namen = set()
    for o in orte:
        d = os.path.join(REPO, *o.split("/")) if o else REPO
        if os.path.isdir(d):
            for n in os.listdir(d):
                if rel in _UEBERLAGERT and (n.startswith("work") or not _hat_inhalt(os.path.join(d, n))):
                    continue        # work directories (not committed) are no components
                namen.add(n)
    return sorted(namen)


if __name__ == "__main__":
    # shell scripts: `python3 -I tools/pfade.py --ort kernel/h` prints the absolute physical path (system: MUTOS_SYSTEM)
    if sys.argv[1:2] == ["--ort"]:
        for a in sys.argv[2:]:
            print(ort(a))
        sys.exit(0)
    for a in sys.argv[1:] or ["userspace/dd/dd.c"]:
        print("%-40s %s" % (a, os.path.relpath(ort(a), REPO)))
