"""laengen.py BOARD [OUT.json]: length of the tracks of every signal net in mm, for laufzeit.py --leitungen; prints the longest."""
import collections
import json
import sys
import pcbnew as P

b, mm, vias = P.LoadBoard(sys.argv[1]), collections.Counter(), collections.Counter()
for t in b.GetTracks():
    if t.Type() == P.PCB_VIA_T:
        vias[t.GetNetname()] += 1
    else:
        mm[t.GetNetname()] += P.ToMM(t.GetLength())
for n in ("GND", "+5V"):
    mm.pop(n, None)
if len(sys.argv) > 2:
    with open(sys.argv[2], "w") as o:
        json.dump({n: round(x, 1) for n, x in sorted(mm.items())}, o, indent=1)
        o.write("\n")
print(", ".join(f"{n} {x:.0f} mm/{vias[n]} vias" for n, x in mm.most_common(12)), f"| {sum(mm.values()) / 1000:.1f} m in {len(mm)} nets")
