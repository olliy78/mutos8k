"""Plan 53 B2a step 1: doc/plus/speichermangel.md lists exactly the heap call sites that tools/plus/speichermangel.py finds
(file:line, one table row each).  Host only, fast.  After a change of line numbers in a listed source, update the table."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import speichermangel  # noqa: E402

DOC = pfade.ort("doc", "plus", "speichermangel.md")


def _doc_keys():
    keys = []
    for z in open(DOC, encoding="utf-8"):
        m = re.match(r"\| [\w/]+ \| `((?:mutos8000/|mutos-plus/)?userspace/[^`]+):(\d+)` \| `(\w+)` \|", z)
        if m:       # plan 66: the table names the physical place; the tool reports logical paths
            keys.append(("%s:%s" % (pfade.logisch(m.group(1)), m.group(2)), m.group(3)))
    return keys


def test_doc_listet_genau_die_gefundenen_stellen():
    gefunden = sorted((key, fn) for _p, key, fn, _t in speichermangel.sites())
    assert gefunden, "script finds nothing"
    assert sorted(_doc_keys()) == gefunden


def test_keine_doppelten_stellen_in_der_tabelle():
    keys = [k for k, _ in _doc_keys()]
    assert len(keys) == len(set(keys))


def test_bekannte_stellen():
    keys = {k for _p, k, _f, _t in speichermangel.sites()}
    assert any(k.startswith("userspace/libc/malloc.c:") for k in keys)
    assert any(k.startswith("userspace/c0/c01.c:") for k in keys)
    assert not any("kregress" in k or "/work/" in k for k in keys)
