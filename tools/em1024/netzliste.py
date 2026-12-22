"""Circuit of the EM1024/MMU board: component types (pin tables) and the net list.  Single source for the KiCad schematic.

Every part is entered with ALL its pins; None = deliberately not connected.  The pins of the GALs are not entered here but
read from em1024mmu/gal/*.pld (nets are connected BY NAME), so schematic and GAL programs cannot drift apart.
Net names: leading N = active low, as in the .pld files.  Blocks: K core, Z U8001 with MMU, I GIDE + RTC (doc/konzept_v2.md).
"""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gal  # noqa: E402

VCC, GND = "+5V", "GND"
IN, OUT, BI, TRI, OC, PAS, PWR = "input", "output", "bidirectional", "tri_state", "open_collector", "passive", "power_in"
DIP = "Package_DIP:DIP-%d_W%smm_Socket"
SHEETS = {                                              # name -> (title, first digit of the references)
    "bus": ("K1520 bus, jumpers, port decoder", 1),
    "pio": ("PIO, attribute memory, latch B0H, mode flip-flops", 2),
    "ram": ("Main memory 1 MB, U880 window", 3),
    "cpu": ("U8001, clock, address latch, registers A33..A36", 4),
    "mapper": ("Segment switch, mapper, protection, fault latch", 5),
    "ide": ("GIDE and RTC", 6),
    "power": ("Supply, pull resistors, LEDs, test points", 7),
}


class Typ:
    """left/right: list of (number, name, electrical type) or None (gap); top/bottom: power pins."""

    def __init__(self, name, fp, left, right, top=(), bottom=(), kicad=None, shape="box", desc=""):
        self.name, self.fp, self.left, self.right = name, fp, list(left), list(right)
        self.top, self.bottom, self.kicad, self.shape, self.desc = list(top), list(bottom), kicad, shape, desc
        self.pins = {}                                  # number -> (name, type)
        for p in self.left + self.right + self.top + self.bottom:
            if p:
                if p[0] in self.pins:
                    raise ValueError(f"{name}: pin {p[0]} twice")
                self.pins[p[0]] = (p[1], p[2])
        self.num = {}                                   # name -> number (unique names only)
        for n, (nm, _) in self.pins.items():
            self.num[nm] = None if nm in self.num else n


def _r(names, numbers, typ):
    return [(str(n), nm, typ) for nm, n in zip(names, numbers)]


def seq(prefix, a, b):
    return [f"{prefix}{i}" for i in range(a, b + (1 if b >= a else -1), 1 if b >= a else -1)]


def _pw(v, g):
    return dict(top=[(str(v), "VCC", PWR)], bottom=[(str(g), "GND", PWR)])


T = {}


def typ(name, *a, **k):
    T[name] = Typ(name, *a, **k)


D20, D24, D28 = DIP % (20, "7.62"), DIP % (24, "7.62"), DIP % (28, "7.62")
typ("74x245", D20, _r(seq("A", 0, 7), range(2, 10), BI) + [None, ("1", "DIR", IN), ("19", "/OE", IN)],
    _r(seq("B", 0, 7), range(18, 10, -1), BI), **_pw(20, 10), kicad="74xx:74HC245", desc="octal bus transceiver, DIR = H: A to B")
for _n, _k in (("74x244", "74HCT244"), ("74x240", "74HCT240")):
    typ(_n, D20, _r(seq("1A", 0, 3), (2, 4, 6, 8), IN) + [("1", "/1OE", IN), None] + _r(seq("2A", 0, 3), (17, 15, 13, 11), IN) + [("19", "/2OE", IN)],
        _r(seq("1Y", 0, 3), (18, 16, 14, 12), TRI) + [None, None] + _r(seq("2Y", 0, 3), (3, 5, 7, 9), TRI),
        **_pw(20, 10), kicad="74xx:" + _k, desc="octal driver" + (", inverting" if _n == "74x240" else ""))
typ("74x573", D20, _r(seq("D", 0, 7), range(2, 10), IN) + [None, ("11", "LE", IN), ("1", "/OE", IN)],
    _r(seq("Q", 0, 7), range(19, 11, -1), TRI), **_pw(20, 10), kicad="74xx:74LS573", desc="octal latch")
typ("74x574", D20, _r(seq("D", 0, 7), range(2, 10), IN) + [None, ("11", "CLK", IN), ("1", "/OE", IN)],
    _r(seq("Q", 0, 7), range(19, 11, -1), TRI), **_pw(20, 10), kicad="74xx:74HCT574", desc="octal register, 3-state")
typ("74x273", D20, _r(seq("D", 0, 7), (3, 4, 7, 8, 13, 14, 17, 18), IN) + [None, ("11", "CLK", IN), ("1", "/MR", IN)],
    _r(seq("Q", 0, 7), (2, 5, 6, 9, 12, 15, 16, 19), OUT), **_pw(20, 10), kicad="74xx:74HCT273", desc="octal register with reset")
typ("74x74", DIP % (14, "7.62"), [("2", "1D", IN), ("3", "1C", IN), ("4", "/1S", IN), ("1", "/1R", IN), None,
                                  ("12", "2D", IN), ("11", "2C", IN), ("10", "/2S", IN), ("13", "/2R", IN)],
    [("5", "1Q", OUT), ("6", "/1Q", OUT), None, None, None, ("9", "2Q", OUT), ("8", "/2Q", OUT)],
    **_pw(14, 7), kicad="74xx:74HCT74", desc="two D flip-flops")
typ("74HCT646", D24, _r(seq("A", 0, 7), range(4, 12), BI) + [None, ("21", "/OE", IN), ("3", "DIR", IN), ("1", "CPAB", IN), ("2", "SAB", IN),
                                                             ("23", "CPBA", IN), ("22", "SBA", IN)],
    _r(seq("B", 0, 7), range(20, 12, -1), BI), **_pw(24, 12), desc="bus transceiver with registers, DIR = H: A to B")
typ("AS6C4008", DIP % (32, "15.24"), _r(seq("A", 0, 18), (12, 11, 10, 9, 8, 7, 6, 5, 27, 26, 23, 25, 4, 28, 3, 31, 2, 30, 1), IN),
    _r(seq("DQ", 0, 7), (13, 14, 15, 17, 18, 19, 20, 21), BI) + [None, ("22", "/CE", IN), ("24", "/OE", IN), ("29", "/WE", IN)],
    **_pw(32, 16), kicad="Memory_RAM:AS6C4008-55PCN", desc="SRAM 512K x 8")
typ("SRAM28", D28, _r(seq("A", 0, 12), (10, 9, 8, 7, 6, 5, 4, 3, 25, 24, 21, 23, 2), IN) + [("26", "A13/CS2", IN), ("1", "A14/NC", IN)],
    _r(seq("DQ", 0, 7), (11, 12, 13, 15, 16, 17, 18, 19), BI) + [None, ("20", "/CE", IN), ("22", "/OE", IN), ("27", "/WE", IN)],
    **_pw(28, 14), kicad="Memory_RAM:CY62256-70PC", desc="fast SRAM 32K x 8 or 8K x 8, 300 mil: pin 26 = H, pin 1 = L")
typ("U855", DIP % (40, "15.24"), _r(seq("D", 0, 7), (19, 20, 1, 40, 39, 38, 3, 2), BI) + [
    None, ("4", "/CE", IN), ("6", "B/A", IN), ("5", "C/D", IN), ("37", "/M1", IN), ("36", "/IORQ", IN), ("35", "/RD", IN),
    ("25", "CLK", IN), None, ("23", "/INT", OC), ("24", "IEI", IN), ("22", "IEO", OUT)],
    _r(seq("PA", 0, 7), (15, 14, 13, 12, 10, 9, 8, 7), BI) + [("16", "/ASTB", IN), ("18", "ARDY", OUT), None]
    + _r(seq("PB", 0, 7), range(27, 35), BI) + [("17", "/BSTB", IN), ("21", "BRDY", OUT)], **_pw(26, 11), desc="PIO (Z84C20, Z80-PIO)")
typ("Z8001", DIP % (48, "15.24"), _r(seq("AD", 0, 15), (1, 38, 39, 40, 43, 41, 44, 45, 48, 2, 3, 4, 5, 6, 10, 9), BI) + [
    None, ("35", "CLK", IN), ("16", "/RESET", IN), ("28", "/WAIT", IN), ("7", "/STOP", IN), ("27", "/BUSREQ", IN), ("8", "/MI", IN),
    ("33", "RES", "no_connect")],
    _r(seq("SN", 0, 6), (26, 25, 37, 24, 42, 46, 47), TRI) + _r(seq("ST", 0, 3), (23, 22, 21, 20), TRI) + [
    ("34", "/AS", TRI), ("19", "/DS", TRI), ("18", "/MREQ", TRI), ("30", "R/W", TRI), ("31", "N/S", TRI), ("32", "B/W", TRI),
    ("29", "/BUSACK", OUT), ("17", "/MO", OUT), None,
    ("15", "/NMI", IN), ("12", "/VI", IN), ("13", "/NVI", IN), ("14", "/SEGT", IN)], **_pw(11, 36), desc="CPU, segmented (UB8001, Z8001)")
typ("RTC72421", DIP % (18, "7.62"), _r(seq("A", 0, 3), (4, 5, 6, 7), IN) + [("2", "/CS0", IN), ("15", "CS1", IN), ("3", "ALE", IN), ("8", "/RD", IN), ("10", "/WR", IN)],
    _r(seq("D", 0, 3), (14, 13, 12, 11), BI) + [None, ("1", "STD.P", OC), ("16", "(VDD)", PAS), ("17", "(VDD)", PAS)],
    top=[("18", "VDD", PWR)], bottom=[("9", "GND", PWR)], desc="real time clock with crystal (Epson)")
typ("OSC14", "Oscillator:Oscillator_DIP-14", [("1", "EN", IN)], [("8", "OUT", OUT)], **_pw(14, 7), kicad="Oscillator:CXO_DIP14", desc="crystal oscillator")
typ("RN9", "Resistor_THT:R_Array_SIP9", [("1", "COM", PAS)], _r(seq("R", 1, 8), range(2, 10), PAS), desc="8 resistors, one common pin")
typ("R", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", [("1", "1", PAS)], [("2", "2", PAS)], shape="R")
typ("LED", "LED_THT:LED_D3.0mm_Horizontal_O1.27mm_Z2.0mm", [("2", "A", PAS)], [("1", "K", PAS)], shape="LED")
typ("D", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", [("2", "A", PAS)], [("1", "K", PAS)], shape="D")
typ("BAT", "Battery:BatteryHolder_Keystone_103_1x20mm", [("1", "+", PAS)], [("2", "-", PAS)], shape="BAT")
typ("C", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm", [], [], [("1", "1", PAS)], [("2", "2", PAS)], shape="C")
typ("CP", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", [], [], [("1", "+", PAS)], [("2", "-", PAS)], shape="CP")
_H = "Connector_PinHeader_2.54mm:PinHeader_%s_P2.54mm_Vertical"
typ("JP2", _H % "1x02", [("1", "1", PAS)], [("2", "2", PAS)])
typ("JP3", _H % "1x03", [("1", "1", PAS), ("3", "3", PAS)], [("2", "2", PAS)])
typ("JP2x2", _H % "2x02", [("1", "1", PAS), ("3", "3", PAS)], [("2", "2", PAS), ("4", "4", PAS)])
typ("TP", _H % "1x01", [("1", "1", PAS)], [])
typ("IDE40", "Connector_IDC:IDC-Header_2x20_P2.54mm_Vertical", [(str(i), str(i), PAS) for i in range(1, 40, 2)],
    [(str(i), str(i), PAS) for i in range(2, 41, 2)], desc="IDE box header")
typ("EFS58", "em1024:EFS_304-58_TGL29331-03", [(f"A{i}", f"A{i}", PAS) for i in range(29, 0, -1)],
    [(f"C{i}", f"C{i}", PAS) for i in range(29, 0, -1)], desc="K1520 plug connector 304-58 TGL 29331/03, angled")

# net name in the GAL source -> net on the board: the address latches drive the memory address directly
ALIAS = {"LA7": "MA7", "LA11": "MA11"}
GAL_OPEN = {"CNT", "Q0", "Q1", "Q2", "ZAEHLT"}          # internal nodes that need a pin but no wire


class Part:
    def __init__(self, ref, typ, value, sheet, block, nets, text):
        self.ref, self.typ, self.value, self.sheet, self.block, self.nets, self.text = ref, typ, value, sheet, block, nets, text


class Board:
    def __init__(self):
        self.parts, self.gals = {}, {}
        self.nr = {}

    def add(self, prefix, tname, value, sheet, block, text, nets, ref=None):
        t = T[tname]
        num = {}
        for k, n in nets.items():
            keys = [k] if k in t.pins else [t.num.get(k)]
            if keys[0] is None:
                keys = [p for p, (nm, _) in t.pins.items() if nm == k]
            if not keys:
                raise ValueError(f"{tname} {text}: no pin {k}")
            for p in keys:
                if p in num:
                    raise ValueError(f"{tname} {text}: pin {p} twice")
                num[p] = n
        num.update({p: {"VCC": VCC, "GND": GND}[nm] for p, (nm, ty) in t.pins.items() if ty == PWR and p not in num and nm in ("VCC", "GND")})
        num.update({p: None for p, (_, ty) in t.pins.items() if ty == "no_connect"})
        if set(num) != set(t.pins):
            raise ValueError(f"{tname} {text}: pins without entry: {sorted(set(t.pins) - set(num))}")
        if ref is None:
            key = (prefix, sheet)
            self.nr[key] = self.nr.get(key, 0) + 1
            ref = f"{prefix}{SHEETS[sheet][1]}{self.nr[key]:02d}"
        if ref in self.parts:
            raise ValueError(f"{ref} twice")
        self.parts[ref] = Part(ref, t, value, sheet, block, num, text)
        return ref

    def add_gal(self, name, sheet, block, text):
        g = gal.lade(name)
        left, right, nets = [], [], {}
        for p, n in enumerate(g.pins, 1):
            if p in (12, 24):
                continue
            if p in g.out:
                ty = OC if p in g.oe else OUT
            else:
                ty = IN if n != "NC" or p < 14 else PAS
            (right if p > 13 else left).append((str(p), n if n != "NC" else f"NC{p}", ty))
            nets[str(p)] = None if n in GAL_OPEN or (n == "NC" and p > 13) else GND if n == "NC" else ALIAS.get(n, n)
        tn = "GAL_" + name.upper()
        typ(tn, D24, left, right, **_pw(24, 12), desc=f"ATF22V10C-15 programmed with {name}.pld")
        ref = self.add("U", tn, f"ATF22V10C-15 {name.upper()}", sheet, block, text, nets)
        self.gals[ref] = name

    def nets(self):
        out = {}
        for r, p in self.parts.items():
            for num, n in p.nets.items():
                if n is not None:
                    out.setdefault(n, []).append((r, num))
        return out


def z(pins, nets):
    pins, nets = list(pins), list(nets) if not isinstance(nets, str) else [nets] * len(list(pins))
    if len(pins) != len(nets):
        raise ValueError(f"{len(pins)} pins, {len(nets)} nets: {pins} {nets}")
    return dict(zip(pins, nets))


def bau():
    b = Board()
    A, B, D, Q, DQ = (seq(x, 0, 7) for x in ("A", "B", "D", "Q", "DQ"))
    KD, BDL, BDH = seq("KD", 0, 7), seq("BD", 0, 7), seq("BD", 8, 15)
    DB = seq("DB", 0, 7)

    # ------------------------------------------------------------------ K1520 bus (TGL 37271/01 table 11)
    x1 = {**z([f"A{i}" for i in (7, 6, 5, 4)], ["DB1", "DB3", "DB5", "DB7"]), **z([f"C{i}" for i in (7, 6, 5, 4)], ["DB0", "DB2", "DB4", "DB6"]),
          **z([f"A{i}" for i in range(19, 15, -1)], ["AB0", "AB2", "AB4", "AB6"]), **z([f"C{i}" for i in range(19, 15, -1)], ["AB1", "AB3", "AB5", "AB7"]),
          **z([f"A{i}" for i in range(14, 10, -1)], ["AB8", "AB10", "AB12", "AB14"]), **z([f"C{i}" for i in range(14, 10, -1)], ["AB9", "AB11", "AB13", "AB15"]),
          "A8": "NWR", "C8": "NRD", "A9": "NMREQ", "C9": "X1_NMEMDI", "A10": "X1_NIEO", "C10": "X1_NIEI", "A20": "NRST", "C20": None, "A21": "TAKT",
          "C21": GND, "A22": "X1_NIODI", "C22": GND, "A23": None, "C23": "X1_NINT", "A24": None, "C24": "NIORQ", "A25": "NRFSH", "C25": "NRDY",
          "A26": "NM1", "C26": None, "A27": "X1_NBAO", "C27": "X1_NBAI", "A28": None, "C28": None, "A29": VCC, "C29": VCC,
          "A15": None, "C15": None, "A3": None, "C3": None, "A1": GND, "A2": GND, "C1": GND, "C2": GND}
    b.add("X", "EFS58", "304-58", "bus", "K", "X1 Systembus", x1, ref="X1")
    x2 = {f"{r}{i}": None for r in "AC" for i in range(1, 30)}
    x2.update({"A1": VCC, "C1": VCC, "A17": "X2_A17", "C17": "X2_C17", "A26": "X2_NIEO1", "C26": "X2_NIEI1", "A28": GND, "C28": GND, "A29": GND, "C29": GND})
    b.add("X", "EFS58", "304-58", "bus", "K", "X2 Koppelbus (optional)", x2, ref="X2")
    b.add("JP", "JP3", "IEI", "bus", "K", "chain input: 1-2 X1, 2-3 X2 (IEI1)", {"1": "X1_NIEI", "2": "NIEI", "3": "X2_NIEI1"})
    b.add("JP", "JP3", "IEO", "bus", "K", "chain output: 1-2 X1, 2-3 X2 (IEO1)", {"1": "X1_NIEO", "2": "NIEO", "3": "X2_NIEO1"})
    b.add("JP", "JP2", "IEI-IEO", "bus", "K", "pass chain 1 through (card on chain 2)", {"1": "X1_NIEI", "2": "X1_NIEO"})
    b.add("JP", "JP2", "IEI1-IEO1", "bus", "K", "pass chain 2 through (card on chain 1)", {"1": "X2_NIEI1", "2": "X2_NIEO1"})
    b.add("JP", "JP2", "BAI-BAO", "bus", "K", "pass the DMA chain through", {"1": "X1_NBAI", "2": "X1_NBAO"})
    b.add("JP", "JP2", "INT", "bus", "K", "interrupt of the PIO", {"1": "X1_NINT", "2": "NINT"})
    b.add("JP", "JP2", "MEMDI", "bus", "K", "disable the RAM of the computer", {"1": "X1_NMEMDI", "2": "NMEMDI"})
    b.add("JP", "JP2", "IODI", "bus", "K", "I/O disable from the bus", {"1": "X1_NIODI", "2": "NIODI"})
    b.add("JP", "JP2x2", "MDI/MDO", "bus", "K", "1-2, 3-4: A17 = MDI; 1-3, 2-4: A17 = MDO", {"1": "X2_A17", "2": "NMDI", "3": "NMDO", "4": "X2_C17"})
    b.add_gal("iodec", "bus", "K", "port decoder A8H..AFH, B0H")
    b.add_gal("kctl", "bus", "K", "bus cycles, U880 memory window")
    b.add("U", "74x245", "74ABT245", "bus", "K", "A11: K1520 data <-> card data KD", {**z(A, DB), **z(B, KD), "DIR": "DIR11", "/OE": GND})

    # ------------------------------------------------------------------ PIO, attribute memory, B0H
    attr = ["PEN", "WEA", "A148", "A158"]
    b.add("U", "U855", "U855D", "pio", "K", "A32: control PIO, ports A8H..ABH", {
        **z(D, KD), "/CE": "NCSPIO", "B/A": "AB0", "C/D": "AB1", "/M1": "NPIOM1", "/IORQ": "NIORQ", "/RD": "NRD", "CLK": "TAKT",
        "/INT": "NINT", "IEI": "PIOIEI", "IEO": "PIOIEO",
        **z(seq("PA", 0, 7), ["A33B0", "A33B1", "A33B2", "NVIREQ", "INT16", "NS", "M8", "TREN"]), "/ASTB": VCC, "ARDY": None,
        **z(seq("PB", 0, 7), ["SG0P", "SG1P", "NRAMEN", "NSTOP", "RESET16", "NTRQ8", None, "NPE"]), "/BSTB": VCC, "BRDY": None})
    b.add("U", "74x573", "74HCT573", "pio", "K", "page latch AB12..15", {
        **z(D, ["AB12", "AB13", "AB14", "AB15"] + [GND] * 4), **z(Q, seq("ATA", 0, 3) + [None] * 4), "LE": "NMREQ", "/OE": GND})
    b.add("U", "SRAM28", "71256SA15TP", "pio", "K", "A22: attribute memory 16 x 4", {
        **z(seq("A", 0, 12), seq("ATA", 0, 3) + [GND] * 9), "A13/CS2": VCC, "A14/NC": GND, **z(DQ, attr + [None] * 4),
        "/CE": GND, "/OE": GND, "/WE": "NWR22"})
    b.add("U", "74x240", "74HCT240", "pio", "K", "attribute write data; four inverters", {
        **z(seq("1A", 0, 3), KD[:4]), **z(seq("1Y", 0, 3), attr), "/1OE": "NWR22",
        **z(seq("2A", 0, 3), ["NAS", "M8", "NIEI", "PIOIEO"]), **z(seq("2Y", 0, 3), ["AS", "NM8", "PIOIEI", "NIEO"]), "/2OE": GND})
    b.add("U", "74x244", "74HCT244", "pio", "K", "read back: attribute, B0H", {
        **z(seq("1A", 0, 3), attr), **z(seq("1Y", 0, 3), KD[:4]), "/1OE": "NRD22",
        **z(seq("2A", 0, 3), ["SG2P", "SG3P", "NWAIT16", "NSEGT"]), **z(seq("2Y", 0, 3), KD[:4]), "/2OE": "NRDB0"})
    b.add("U", "74x273", "74HCT273", "pio", "K", "latch B0H: segment bits 2, 3, step bit, test LED", {
        **z(D, KD), **z(Q, ["SG2P", "SG3P", "DGO", None, None, None, None, "TESTLED"]), "CLK": "NWRB0", "/MR": "NRST"})
    b.add("U", "74x74", "74ACT74", "pio", "K", "1: A29 8/16 mode; 2: vectored interrupt request", {
        "1D": VCC, "1C": "A29CLK", "/1S": "NRES16", "/1R": "NA29R", "1Q": "M8", "/1Q": "M8LED",
        "2D": VCC, "2C": "NWR34", "/2S": VCC, "/2R": "NINTCL", "2Q": None, "/2Q": "NVIREQ"})

    # ------------------------------------------------------------------ main memory
    b.add_gal("ramctl", "ram", "K", "main memory control")
    for txt, ce, bd in (("even bytes (BD8..15)", "NCEH", BDH), ("odd bytes (BD0..7)", "NCEL", BDL)):
        b.add("U", "AS6C4008", "AS6C4008-55PCN", "ram", "K", txt, {**z(seq("A", 0, 18), seq("MA", 1, 19)), **z(DQ, bd), "/CE": ce, "/OE": "NOEM", "/WE": "NWEM"})
    for txt, oe, bd in (("U880 data, even bytes", "NOEDH", BDH), ("U880 data, odd bytes", "NOEDL", BDL)):
        b.add("U", "74x245", "74ABT245", "ram", "K", txt, {**z(A, DB), **z(B, bd), "DIR": "NRD", "/OE": oe})
    adr = seq("AB", 1, 13) + ["A148", "A158", "SG0P", "SG1P", "SG2P", "SG3P"] + [GND] * 5
    ma = seq("MA", 1, 19) + [None] * 5
    pi, po = seq("1A", 0, 3) + seq("2A", 0, 3), seq("1Y", 0, 3) + seq("2Y", 0, 3)
    for i in range(3):
        b.add("U", "74x244", "74HCT244", "ram", "K", "U880 address -> MA", {
            **z(pi, adr[8 * i:8 * i + 8]), **z(po, ma[8 * i:8 * i + 8]), "/1OE": "NM8", "/2OE": "NM8"})

    # ------------------------------------------------------------------ U8001
    b.add("U", "Z8001", "UB8001C", "cpu", "Z", "A37: CPU", {
        **z(seq("AD", 0, 15), seq("AD", 0, 15)), "CLK": "CLK", "/RESET": "NRESCPU", "/WAIT": "NWAIT16", "/STOP": "NSTOP", "/BUSREQ": "NBUSRQ", "/MI": "NTRQ8",
        **z(seq("SN", 0, 6), ["SN0", "SN1", "SN2", "SN3", None, None, "SN6"]), **z(seq("ST", 0, 3), seq("ST", 0, 3)),
        "/AS": "NAS", "/DS": "NDS", "/MREQ": "NMREQ16", "R/W": "RW", "N/S": "NS", "B/W": "BW", "/BUSACK": "NBUSAK", "/MO": "MO",
        "/NMI": VCC, "/VI": "NVIREQ", "/NVI": "NNVI", "/SEGT": "NSEGT"})
    b.add("U", "OSC14", "16 MHz", "cpu", "Z", "clock", {"EN": None, "OUT": "OSC16"})
    b.add("U", "74x74", "74ACT74", "cpu", "Z", "clock divider by 4", {
        "1D": "DIVA", "1C": "OSC16", "/1S": VCC, "/1R": VCC, "1Q": "OSC8", "/1Q": "DIVA",
        "2D": "DIVB", "2C": "OSC8", "/2S": VCC, "/2R": VCC, "2Q": "CLKQ", "/2Q": "DIVB"})
    b.add("R", "R", "33", "cpu", "Z", "clock line damping", {"1": "CLKQ", "2": "CLK"})
    b.add("U", "74x74", "74ACT74", "cpu", "Z", "1: RESET, 2: WAIT synchronised to CLK", {
        "1D": "RESET16", "1C": "CLK", "/1S": VCC, "/1R": VCC, "1Q": None, "/1Q": "NRESCPU",
        "2D": "NWAITD", "2C": "CLK", "/2S": VCC, "/2R": VCC, "2Q": "NWAIT16", "/2Q": None})
    for txt, ad, bd in (("A43: AD8..15 <-> BD8..15", seq("AD", 8, 15), BDH), ("A52: AD0..7 <-> BD0..7", seq("AD", 0, 7), BDL)):
        b.add("U", "74x245", "74ABT245", "cpu", "Z", txt, {**z(A, ad), **z(B, bd), "DIR": "DIRAD", "/OE": "M8"})
    b.add("U", "74x573", "74HCT573", "cpu", "Z", "A44: address latch A0..A7", {**z(D, BDL), **z(Q, ["LA0"] + seq("MA", 1, 7)), "LE": "AS", "/OE": "M8"})
    b.add("U", "74x573", "74HCT573", "cpu", "Z", "A44: address latch A8..A15", {
        **z(D, BDH), **z(Q, seq("MA", 8, 11) + seq("LA", 12, 15)), "LE": "AS", "/OE": "M8"})
    b.add_gal("status", "cpu", "Z", "status decoder")
    b.add_gal("mode", "cpu", "Z", "8/16 mode, step counter (bring-up: mode_diag)")
    b.add("U", "74x273", "74HCT273", "cpu", "Z", "A33: control register of the U8001", {
        **z(D, BDL), **z(Q, ["A33B0", "A33B1", "A33B2", "A33B3", "INT16", "A33B5", "A33B6", "A33B7"]), "CLK": "NWRA33", "/MR": "NRES16"})
    b.add("U", "74x574", "74HCT574", "cpu", "Z", "A34: vector, U880 -> U8001 (ADH)", {**z(D, KD), **z(Q, BDL), "CLK": "NWR34", "/OE": "NVIACK"})
    b.add("U", "74x574", "74HCT574", "cpu", "Z", "A35: status-16, U8001 -> U880 (AEH)", {**z(D, BDH), **z(Q, KD), "CLK": "NWRA33", "/OE": "NRD35"})
    b.add("U", "74x574", "74HCT574", "cpu", "Z", "A36: status-8, U880 -> U8001 (ACH)", {**z(D, KD), **z(Q, BDH), "CLK": "NWR36", "/OE": "NRDA36"})

    # ------------------------------------------------------------------ mapper
    seg = seq("SG", 0, 3)
    page, pd = seq("MA", 12, 19), ["PV", "PW", "PX"] + seq("PD", 3, 7)
    idx = seq("LA", 12, 15) + seg + ["IDX8"] + seq("CTX", 0, 3)
    b.add_gal("segsel", "mapper", "Z", "A42: segment switch, cycle class")
    b.add_gal("mapctl", "mapper", "Z", "table access, protection")
    b.add("U", "74x273", "74HCT273", "mapper", "Z", "mapper register", {
        **z(D, seq("BD", 0, 4) + [GND, "BD6", GND]), **z(Q, seq("CTX", 0, 3) + ["MAPEN", None, "PROTEN", None]), "CLK": "NSPW", "/MR": "NRES16"})
    b.add("U", "74x244", "74HCT244", "mapper", "Z", "bypass, unmapped cycles", {
        **z(pi, seq("LA", 12, 15) + seg), **z(po, page), "/1OE": "NOEBYP", "/2OE": "NOEBYP"})
    b.add("U", "SRAM28", "71256SA15TP", "mapper", "Z", "map: page number", {
        **z(seq("A", 0, 12), idx), "A13/CS2": VCC, "A14/NC": GND, **z(DQ, page), "/CE": GND, "/OE": "NOEMAP", "/WE": "NWEMAP"})
    b.add("U", "SRAM28", "71256SA15TP", "mapper", "Z", "protection: valid, writable, warning", {
        **z(seq("A", 0, 12), idx), "A13/CS2": VCC, "A14/NC": GND, **z(DQ, pd), "/CE": GND, "/OE": "NOEPRO", "/WE": "NWEPRO"})
    b.add("U", "74x245", "74ABT245", "mapper", "Z", "table window, map", {**z(A, page), **z(B, BDH), "DIR": "RW", "/OE": "NE245M"})
    b.add("U", "74x245", "74ABT245", "mapper", "Z", "table window, protection", {**z(A, pd), **z(B, BDL), "DIR": "RW", "/OE": "NE245P"})
    b.add("U", "74x74", "74ACT74", "mapper", "Z", "1: VT samples a violation; 2: SEGT request", {
        "1D": "VIOLM", "1C": "CLK", "/1S": VCC, "/1R": VCC, "1Q": "VTQ", "/1Q": "NVTQ",
        "2D": GND, "2C": GND, "/2S": "NVTQ", "/2R": "NSEGCL", "2Q": "SEGTQ", "/2Q": "NSEGT"})
    b.add("U", "74x574", "74HCT574", "mapper", "Z", "fault latch: page, segment", {
        **z(D, seq("LA", 12, 15) + seg), **z(Q, BDL), "CLK": "VTQ", "/OE": "NSPR"})
    b.add("U", "74x574", "74HCT574", "mapper", "Z", "fault latch: kind of access", {
        **z(D, [VCC, "RW", "IDX8", "PV", "PW", "PX", GND, GND]), **z(Q, BDH), "CLK": "VTQ", "/OE": "NSPR"})

    # ------------------------------------------------------------------ GIDE, RTC
    b.add_gal("gide", "ide", "I", "IDE and RTC control")
    b.add("U", "74HCT646", "74HCT646", "ide", "I", "#1: KD <-> IDE D0..7", {
        **z(A, KD), **z(B, seq("IDB", 0, 7)), "/OE": "NG1", "DIR": "NIORD", "CPAB": "LH", "SAB": "SAB1", "CPBA": GND, "SBA": GND})
    b.add("U", "74HCT646", "74HCT646", "ide", "I", "#2: KD <-> IDE D8..15", {
        **z(A, KD), **z(B, seq("IDB", 8, 15)), "/OE": "NG2", "DIR": "NRD", "CPAB": GND, "SAB": GND, "CPBA": "LH", "SBA": VCC})
    ide = {str(p): GND for p in (2, 19, 22, 24, 26, 28, 30, 40)}
    ide.update({str(17 - 2 * i): f"IDED{i}" for i in range(8)})
    ide.update({str(4 + 2 * i): f"IDED{8 + i}" for i in range(8)})
    ide.update({"1": "NRST", "20": "IDE20", "21": "DMARQ", "23": "NIOWR", "25": "NIORD", "27": "IORDY", "29": "NDMACK", "31": None, "32": None,
                "33": "AB1", "34": None, "35": "AB0", "36": "AB2", "37": "NCS0", "38": "NCS1", "39": "NDASP"})
    b.add("X", "IDE40", "IDE", "ide", "I", "disk or DOM", ide, ref="X3")
    b.add("JP", "JP2", "IDE pin 20", "ide", "I", "+5 V for a DOM (pull pin 20 otherwise)", {"1": VCC, "2": "IDE20"})
    b.add("U", "RTC72421", "RTC72421A", "ide", "I", "clock, base + 5, register number on AB8..11", {
        **z(seq("A", 0, 3), seq("AB", 8, 11)), "/CS0": "NRTCCS", "CS1": VCC, "ALE": VCC, "/RD": "NRD", "/WR": "NWR", **z(seq("D", 0, 3), KD[:4]),
        "STD.P": None, "(VDD)": None, "VDD": "VRTC"})
    b.add("D", "D", "BAT43", "ide", "I", "RTC supply from +5 V", {"A": VCC, "K": "VRTC"})
    b.add("D", "D", "BAT43", "ide", "I", "RTC supply from the battery", {"A": "VBAT", "K": "VRTC"})
    b.add("BT", "BAT", "CR2032", "ide", "I", "battery holder, flat", {"+": "VBAT", "-": GND})
    b.add("R", "R", "1k", "ide", "I", "IORDY pull-up", {"1": VCC, "2": "IORDY"})
    b.add("R", "R", "5k6", "ide", "I", "DMARQ pull-down", {"1": "DMARQ", "2": GND})
    b.add("R", "R", "10k", "ide", "I", "DMACK pull-up", {"1": VCC, "2": "NDMACK"})
    b.add("R", "R", "10k", "ide", "I", "D7 pull-down: no disk", {"1": "IDED7", "2": GND})
    for i in range(16):
        b.add("R", "R", "33", "ide", "I", "", {"1": f"IDB{i}", "2": f"IDED{i}"})

    # ------------------------------------------------------------------ pull resistors, LEDs, supply
    r8 = seq("R", 1, 8)
    b.add("RN", "RN9", "10k", "power", "K", "pull-up: PIO port B, flip-flops", {"COM": VCC, **z(r8, [
        "NRAMEN", "RESET16", "NTRQ8", "NPE", "NSTOP", "NRES16", "NA29R", "NINTCL"])})
    b.add("RN", "RN9", "10k", "power", "K", "pull-up: U8001 bus released, bus inputs", {"COM": VCC, **z(r8, [
        "NAS", "NDS", "NMREQ16", "RW", "NWAIT16", "NSEGT", "NMDI", "NIODI"])})
    b.add("RN", "RN9", "10k", "power", "K", "pull-down", {"COM": GND, **z(r8, ["INT16", "NS", "TREN", "LA0", "LA12", "LA13", "LA14", "LA15"])})
    b.add("RN", "RN9", "10k", "power", "K", "BD0..7", {"COM": VCC, **z(r8, BDL)})
    b.add("RN", "RN9", "10k", "power", "K", "BD8..15", {"COM": VCC, **z(r8, BDH)})
    b.add("RN", "RN9", "4k7", "power", "K", "KD: open bits read as 1", {"COM": VCC, **z(r8, KD)})
    for name, block, a, k, val in (("+5V", "K", VCC, GND, "1k5"), ("8-BIT", "K", VCC, "M8LED", "1k5"), ("RAM EIN", "K", VCC, "NRAMEN", "2k7"),
                                   ("TEST", "K", "TESTLED", GND, "1k5"), ("RUN", "Z", VCC, "NLEDRUN", "1k5"), ("INT", "Z", VCC, "NVIREQ", "1k5"),
                                   ("MMU", "Z", "MAPEN", GND, "1k5"), ("SEGT", "Z", VCC, "NSEGT", "1k5"), ("HDD", "I", VCC, "NDASP", "1k5")):
        mid = "LED_" + name.replace("+5V", "5V").replace("-", "").replace(" ", "")
        b.add("R", "R", val, "power", block, "", {"1": a, "2": mid})
        b.add("D", "LED", name, "power", block, "LED, 2 mA type", {"A": mid, "K": k})
    for net, block in ((GND, "K"), (GND, "K"), (VCC, "K"), ("CLK", "Z"), ("NRST", "K")):
        b.add("TP", "TP", net, "power", block, "", {"1": net})
    for ref, p in list(b.parts.items()):
        if ref[0] == "U":
            for _ in range(2 if p.typ.name in ("Z8001", "AS6C4008") else 1):
                b.add("C", "C", "100n", "power", p.block, ref, {"1": VCC, "2": GND})
    for txt in ("X1", "X2", "X3"):
        b.add("C", "CP", "47u/16V", "power", "I" if txt == "X3" else "K", txt, {"1": VCC, "2": GND})
    return b
