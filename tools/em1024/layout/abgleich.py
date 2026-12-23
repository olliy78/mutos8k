"""abgleich.py BOARD [--setzen OUT] [--anordnung FILE]: does every pad carry the net of the circuit?

KiCad's rule check cannot see a pad that has no net at all.  --setzen puts the nets of the circuit on the pads of a board whose pads have
none (nothing is routed; luecken.py does that afterwards).  A pad with another net than in the circuit is always an error.
--anordnung: compare with the pins of this placement instead of em1024mmu.net.  Exit 1 if something differs."""
import argparse
import json
import sys
import pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import pcbnew as P  # noqa: E402
import netzliste  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("board")
ap.add_argument("--setzen", metavar="OUT")
ap.add_argument("--anordnung")
a = ap.parse_args()
nb, b = netzliste.bau(), P.LoadBoard(a.board)
if a.anordnung:
    for r, ch in json.loads(pathlib.Path(a.anordnung).read_text())["pins"].items():
        nb.parts[r].nets.update(ch)
seen, empty, wrong = set(), [], []
for f in b.GetFootprints():
    r = f.GetReference()
    if r not in nb.parts:
        if not f.GetAttributes() & P.FP_BOARD_ONLY:
            wrong.append(f"{r}: not in the circuit")
        continue
    seen.add(r)
    for p in f.Pads():
        want, have = nb.parts[r].nets.get(p.GetNumber()) or "", p.GetNetname()
        if want == have:
            continue
        if have:
            wrong.append(f"{r}.{p.GetNumber()}: {have}, circuit {want or 'open'}")
        else:
            empty.append(f"{r}.{p.GetNumber()}={want}")
            if a.setzen:
                p.SetNet(b.FindNet(want))
wrong += [f"{r}: missing on the board" for r in sorted(set(nb.parts) - seen)]
print(f"{len(seen)} parts, {len(empty)} pads without their net, {len(wrong)} errors")
print(*wrong, " ".join(empty), sep="\n")
if a.setzen and not wrong:
    b.Save(a.setzen)
sys.exit(bool(wrong or empty and not a.setzen))
