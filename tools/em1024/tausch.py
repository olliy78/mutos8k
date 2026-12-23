#!/usr/bin/env python3
"""Carry the exchanged pins of a placement into the circuit: em1024mmu.net and the pin lists of the .pld files.  Stdlib only.

  tausch.py zeigen PLACEMENT.json        what changes: exchanged pins per part
  tausch.py uebernehmen PLACEMENT.json   write em1024mmu/schaltung/em1024mmu.net and em1024mmu/gal/*.pld
  tausch.py gleich PLACEMENT.json        exit 1 if the circuit does not have the pins of the placement

PLACEMENT.json = result of bestueckung.py; its "pins" are absolute ({ref: {pin: net}}), so a second run changes nothing.
Only the order of the pins changes.  The equations of a GAL name signals, not pins; they stay as they are.
Afterwards: schaltplan.py schreiben, cpp.py, all tests of the board.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bestueckung  # noqa: E402
import gal  # noqa: E402
import netzliste  # noqa: E402

SOCKET = {"mode": ("mode_diag",)}                       # other sources for the same socket: same order of the pins


def neue_pins(board, pins):
    """{source: [old pin number of the signal now at pin 1, 2, .. 24]} for the exchanged GALs."""
    out = {}
    for text, slots in bestueckung.gruppen(board):
        ref = slots[0][2][0][0]
        if ref not in board.gals or ref not in pins:
            continue
        old, new = board.parts[ref].nets, {**board.parts[ref].nets, **pins[ref]}
        order = out.setdefault(board.gals[ref], list(range(1, 25)))
        nums = [n for _, _, ((_, n),) in slots]
        rest = list(nums)
        for n in nums:                                  # pins with their old signal first, then wired ones, at last the silent outputs
            if new[n] == old[n] and new[n] is not None:
                rest.remove(n)
        todo = [n for n in nums if new[n] != old[n] or new[n] is None]
        for n in [n for n in todo if new[n] is not None]:
            k = next(k for k in rest if old[k] == new[n])
            rest.remove(k)
            order[int(n) - 1] = int(k)
        need = {n: k for k, _, ((_, n),) in slots}
        silent = [n for n in todo if new[n] is None]
        if text.endswith("output"):                     # the register with the most terms to the pin with the most terms, else the old place
            if set(silent) != set(rest):
                silent.sort(key=lambda n: gal.TERMS[int(n)], reverse=True)
                rest.sort(key=lambda k: need[k], reverse=True)
        for n, k in zip(silent, rest):
            order[int(n) - 1] = int(k)
    for src, others in SOCKET.items():
        for o in others:
            if src in out:
                out[o] = out[src]
    return out


def pld(text, order):
    """The source with its 24 pin names (two lines after the signature) in the new order."""
    lines = text.split("\n")
    names = (lines[2] + " " + lines[3]).split()
    if len(names) != 24:
        raise netzliste.Error("pin list is not on two lines")
    names = [names[k - 1] for k in order]
    wide = [max(len(a), len(b)) for a, b in zip(names[:12], names[12:])]
    lines[2:4] = [" ".join(n.ljust(w) for n, w in zip(row, wide)).rstrip() for row in (names[:12], names[12:])]
    return "\n".join(lines)


def netz(text, board, pins, orders):
    """The netlist file with exchanged nodes and GAL pin names; everything else, also the order of the nets, stays byte for byte."""
    typ = {board.parts[r].typ.name: (src, r) for r, src in board.gals.items()}
    names = {}                                          # (libpart, pin) -> (name, type)
    for t, (src, _) in typ.items():
        if src in orders:
            p = board.parts[typ[t][1]].typ.pins
            for n, k in enumerate(orders[src], 1):
                nm, ty = p[str(k)]
                names[t, str(n)] = (f"NC{n}" if nm == f"NC{k}" else nm, ty)
    head, nets = text.split("\n  (nets\n")
    parts = re.split(r'(?=    \(libpart )', head)
    for i, block in enumerate(parts):
        t = re.match(r'    \(libpart \(lib "[^"]*"\) \(part "([^"]*)"\)', block)
        if t:
            def pin(m, t=t.group(1)):
                nm, ty = names.get((t, m.group(1)), m.groups()[1:])
                return f'(pin (num "{m.group(1)}") (name "{nm}") (type "{ty}"))'
            parts[i] = re.sub(r'\(pin \(num "([^"]*)"\) \(name "([^"]*)"\) \(type "([^"]*)"\)\)', pin, block)
    new = {r: {**p.nets, **pins.get(r, {})} for r, p in board.parts.items()}

    def shown(r, n):                                    # name as written in the file, type
        p = board.parts[r].typ
        nm, ty = names.get((p.name, n), p.pins[n])
        return old_text.get((r, n), nm) if (p.name, n) not in names else nm, ty

    old_text = {(r, n): f for r, n, f in re.findall(r'\(node \(ref "([^"]*)"\) \(pin "([^"]*)"\) \(pinfunction "([^"]*)"\)', nets)}
    old_name, order, seen = {}, [], {}
    for m in re.finditer(r'\(net \(code "\d+"\) \(name "([^"]*)"\) \(class "Default"\)\n((?:      \(node .*\n?)+)', nets):
        order.append(m.group(1))
        seen[m.group(1)] = re.findall(r'\(ref "([^"]*)"\) \(pin "([^"]*)"\)', m.group(2))
        for q in seen[m.group(1)]:
            old_name[q] = m.group(1)
    wired = [n for n in order if not n.startswith("unconnected-")]
    at = {n: [] for n in wired}
    opened = []
    for r, d in new.items():
        for n, v in d.items():
            (at[v] if v else opened).append((r, n))
    key = {q: (q[0], q[1]) for q in ((r, n) for r, p in board.parts.items() for n in p.typ.pins)}
    rows = []

    def net(name, nodes, tail=""):
        z = [f'    (net (code "{len(rows) + 1}") (name "{name}") (class "Default")']
        for r, n in nodes:
            f, ty = shown(r, n)
            z.append(f'      (node (ref "{r}") (pin "{n}") (pinfunction "{f}") (pintype "{ty}{tail}"))')
        rows.append("\n".join(z) + ")")
    for n in wired:
        net(n, seen[n] if set(seen[n]) == set(at[n]) else sorted(at[n], key=key.get))
    before = [q for n in order if n not in at for q in seen[n]]
    for r, n in [q for q in before if q in opened] + sorted(set(opened) - set(before), key=key.get):
        t, (f, ty) = board.parts[r].typ, shown(r, n)
        name = old_name.get((r, n), "")
        if not name.startswith("unconnected-") or (t.name, n) in names:
            name = f"unconnected-({r}{einheit(t, n)}-{f}-Pad{n})"
        net(name, [(r, n)], "" if ty == "no_connect" else "+no_connect")
    return "".join(parts) + "\n  (nets\n" + "\n".join(rows) + "))\n"


def einheit(t, n):
    """Letter of the unit a pin belongs to, as KiCad writes it into the name of an open net."""
    if t.name in ("74x244", "74x240", "74x74"):
        return "AB"[t.pins[n][0].lstrip("/")[0] == "2"]
    return "" if t.name in ("RN9", "R") else "A"


def berechne(best):
    """(text of the netlist, {source: text}, exchanged pins that are new)."""
    board = netzliste.bau()
    now = {r: {n: v for n, v in ch.items() if board.parts[r].nets[n] != v} for r, ch in best["pins"].items()}
    now = {r: ch for r, ch in now.items() if ch}
    orders = neue_pins(board, now)
    src = {n: (gal.GAL / f"{n}.pld").read_text(encoding="ascii") for n in orders}
    return netz(netzliste.NETZ.read_text(encoding="ascii"), board, now, orders), {n: pld(t, orders[n]) for n, t in src.items()}, now


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("zeigen", "uebernehmen", "gleich"):
        print(__doc__)
        return 2
    text, src, now = berechne(json.loads(pathlib.Path(sys.argv[2]).read_text()))
    if sys.argv[1] == "gleich":
        print(f"{sum(map(len, now.values()))} pins differ")
        return int(bool(now))
    if sys.argv[1] == "zeigen":
        for r in sorted(now, key=netzliste.natural):
            print(r, " ".join(f"{n}={v or '-'}" for n, v in now[r].items()))
        return 0
    if now:
        for n, t in src.items():
            (gal.GAL / f"{n}.pld").write_text(t, encoding="ascii")
        netzliste.NETZ.write_text(text, encoding="ascii")
    netzliste.bau()                                     # reads everything back, GAL pins against the sources
    print(f"{sum(map(len, now.values()))} pins of {len(now)} parts, {len(src)} GAL sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
