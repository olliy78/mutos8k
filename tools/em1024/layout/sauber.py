"""sauber.py BOARD DRC.json: take out stitching vias that hang on a loose island, fill again."""
import sys, json, pcbnew as P
b = P.LoadBoard(sys.argv[1]); bad = {i["uuid"] for v in json.load(open(sys.argv[2]))["violations"] if v["type"] in ("via_dangling",) for i in v["items"]}; n = 0
for t in list(b.GetTracks()):
    if t.Type() == P.PCB_VIA_T and t.GetNetname() == "GND" and t.m_Uuid.AsString() in bad: b.Delete(t); n += 1
P.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("removed", n, "open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(sys.argv[1])
