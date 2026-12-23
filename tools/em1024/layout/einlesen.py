"""einlesen.py BOARD.kicad_pcb SESSION.ses OUT.kicad_pcb: import a routed session and fill the planes."""
import sys
import pcbnew as P

src, ses, out = sys.argv[1:4]
b = P.LoadBoard(src)
if not P.ImportSpecctraSES(b, ses):
    sys.exit("import failed")
P.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
vias = sum(t.Type() == P.PCB_VIA_T for t in b.GetTracks())
print("open", b.GetConnectivity().GetUnconnectedCount(False), "vias", vias)
P.SaveBoard(out, b)
