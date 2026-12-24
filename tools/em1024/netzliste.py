#!/usr/bin/env python3
"""Read the circuit of the EM1024/MMU board from em1024mmu/schaltung/em1024mmu.net, the only source of the circuit.  Stdlib only.

  netzliste.py zeigen [REF ...]   all pins of the parts (default: all parts) with their nets

The file is a KiCad netlist (S-expression, format "E").  Beyond the standard fields it uses
  component properties  Function (text), Block (K = core, Z = U8001 with MMU, I = GIDE + RTC),
                        GalSource (name of the .pld), GalAlias ("NAME=NET ..." signals wired to a net of another name),
                        GalOpen (signals of the .pld that have a pin but deliberately no wire)
  libpart field         KiCadSymbol (symbol of the KiCad library with the same pin numbers)
Pin names are written as KiCad does (~{OE}), here they are /OE.  An open pin is a net "unconnected-(REF-NAME-PadN)" with
one node of pin type "+no_connect".  GAL pins are checked against em1024mmu/gal/*.pld.
Net names: leading N = active low.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gal  # noqa: E402

NETZ = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "schaltung" / "em1024mmu.net"
VCC, GND = "+5V", "GND"
TYPES = ("input", "output", "bidirectional", "tri_state", "open_collector", "passive", "power_in", "power_out", "no_connect")
TITLE = "EM1024/MMU: "                                  # prefix of the sheet titles


class Error(ValueError):
    pass


class Typ:
    """Component type (libpart).  left/right/top/bottom/shape belong to the drawing and are set by anordnung.py."""

    def __init__(self, name, fp, pins, kicad=None, desc=""):
        self.name, self.fp, self.pins, self.kicad, self.desc = name, fp, pins, kicad, desc  # pins: number -> (name, type)
        self.left, self.right, self.top, self.bottom, self.shape = [], [], [], [], "box"
        self.num = {}                                   # name -> number (unique names only)
        for n, (nm, _) in pins.items():
            self.num[nm] = None if nm in self.num else n


def raster(fp):
    """Footprint without the lead pitch: an axial resistor may stand on another pitch than its type where the room is short."""
    return re.sub(r"(:R_Axial_\S+?)_P[\d.]+mm", r"\1", fp)


class Part:
    def __init__(self, ref, typ, value, sheet, block, nets, text, props, fp=None):
        self.ref, self.typ, self.value, self.sheet, self.block, self.nets, self.text = ref, typ, value, sheet, block, nets, text
        self.props = props                              # all properties of the component
        self.fp = fp or typ.fp                          # footprint, see raster()


class Board:
    def __init__(self):
        self.parts, self.gals = {}, {}                  # parts in file order; gals: ref -> name of the .pld
        self.sheets = {}                                # name -> (title, first digit of the references)

    def nets(self):
        out = {}
        for r, p in self.parts.items():
            for num, n in p.nets.items():
                if n is not None:
                    out.setdefault(n, []).append((r, num))
        return out


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


# ---------------------------------------------------------------- S-expressions
def parse(text):
    stack, depth_line = [[]], []
    line = 1
    for m in re.finditer(r'(\n)|(\()|(\))|"((?:\\.|[^"\\\n])*)"|([^\s()"]+)|(")', text):
        nl, op, cl, quoted, atom, bad = m.groups()
        if nl:
            line += 1
        elif op:
            stack.append([])
            depth_line.append(line)
        elif cl:
            if len(stack) < 2:
                raise Error(f"line {line}: ')' without '('")
            x = stack.pop()
            stack[-1].append(x)
            depth_line.pop()
        elif bad:
            raise Error(f"line {line}: string not closed")
        else:
            stack[-1].append(atom if quoted is None else re.sub(r"\\(.)", r"\1", quoted))
    if depth_line:
        raise Error(f"line {depth_line[-1]}: '(' never closed")
    if len(stack[0]) != 1 or stack[0][0][:1] != ["export"]:
        raise Error("not a KiCad netlist: one (export ...) expected")
    return stack[0][0]


def _all(node, key):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == key]


def _one(node, key, what):
    found = _all(node, key)
    if len(found) != 1:
        raise Error(f"{what}: exactly one ({key} ...) expected, found {len(found)}")
    return found[0]


def _val(node, key, what, default=None):
    """Value of (key value) below node."""
    if not _all(node, key) and default is not None:
        return default
    x = _one(node, key, what)
    if len(x) != 2 or not isinstance(x[1], str):
        raise Error(f"{what}: ({key} VALUE) expected")
    return x[1]


def _named(node, key, what):
    """{name: value} of (key (name "n") "v") or (key (name "n") (value "v")) entries."""
    out = {}
    for x in _all(node, key):
        name = _val(x, "name", what)
        rest = [y for y in x[1:] if not (isinstance(y, list) and y[0] == "name")]
        value = rest[0] if rest else ""
        if isinstance(value, list):
            value = value[1] if len(value) > 1 else ""
        if name in out:
            raise Error(f"{what}: {key} {name} twice")
        out[name] = value
    return out


def plain(name):
    """Pin name in the file -> name in the model: ~{OE} -> /OE."""
    return re.sub(r"^~\{(.*)\}$", r"/\1", name)


# ---------------------------------------------------------------- the netlist
def _sheets(design):
    out = {}
    for s in _all(design, "sheet"):
        name = _val(s, "name", "sheet").strip("/")
        if not name:
            continue                                    # root sheet
        title = _val(_one(s, "title_block", f"sheet {name}"), "title", f"sheet {name}")
        out[name] = (title.removeprefix(TITLE), int(_val(s, "number", f"sheet {name}")) - 1)
    out = dict(sorted(out.items(), key=lambda x: x[1][1]))
    if [d for _, d in out.values()] != list(range(1, len(out) + 1)):
        raise Error("design: the sheets must be numbered 1 (root), 2, 3, ...")
    return out


def _libparts(root):
    out = {}
    for lp in _all(_one(root, "libparts", "netlist"), "libpart"):
        name = _val(lp, "part", "libpart")
        what = f"libpart {name}"
        if name in out:
            raise Error(f"{what} twice")
        fields = _named(_one(lp, "fields", what), "field", what)
        pins = {}
        for p in _all(_one(lp, "pins", what), "pin"):
            num = _val(p, "num", what)
            ty = _val(p, "type", f"{what} pin {num}")
            if num in pins:
                raise Error(f"{what}: pin {num} twice")
            if ty not in TYPES:
                raise Error(f"{what} pin {num}: unknown pin type {ty}")
            pins[num] = (plain(_val(p, "name", f"{what} pin {num}")), ty)
        if not fields.get("Footprint"):
            raise Error(f"{what}: field Footprint missing")
        out[name] = Typ(name, fields["Footprint"], dict(sorted(pins.items(), key=lambda x: natural(x[0]))),
                        fields.get("KiCadSymbol"), _val(lp, "description", what, ""))
    return out


def _components(root, board, types):
    for c in _all(_one(root, "components", "netlist"), "comp"):
        ref = _val(c, "ref", "component")
        if ref in board.parts:
            raise Error(f"{ref}: duplicate reference")
        lib = _val(_one(c, "libsource", ref), "part", ref)
        if lib not in types:
            raise Error(f"{ref}: libpart {lib} missing in (libparts ...)")
        t = types[lib]
        props = _named(c, "property", ref)
        if _all(c, "fields"):
            for k, v in _named(_one(c, "fields", ref), "field", ref).items():
                if k in props and props[k] != v:
                    raise Error(f"{ref}: field and property {k} differ: {v!r}, {props[k]!r}")
        fp = _val(c, "footprint", ref)
        if raster(fp) != raster(t.fp):
            raise Error(f"{ref}: footprint {fp} differs from libpart {lib}: {t.fp}")
        sheet = _val(_one(c, "sheetpath", ref), "names", ref).strip("/")
        if sheet not in board.sheets:
            raise Error(f"{ref}: unknown sheet /{sheet}/")
        for k in ("Function", "Block"):
            if k not in props:
                raise Error(f"{ref}: property {k} missing")
        board.parts[ref] = Part(ref, t, _val(c, "value", ref), sheet, props["Block"], {}, props["Function"], props, fp)


def _nets(root, board):
    names, used = set(), {}
    for net in _all(_one(root, "nets", "netlist"), "net"):
        name = _val(net, "name", "net")
        local = name.split("/")                         # KiCad writes local nets as /sheet/NAME
        if len(local) == 3 and not local[0] and local[1] in board.sheets:
            name = local[2]
        if name in names:
            raise Error(f"net {name} twice")
        names.add(name)
        is_open = name.startswith("unconnected-")
        nodes = _all(net, "node")
        if is_open and len(nodes) != 1:
            raise Error(f"net {name}: an unconnected net has exactly one node, found {len(nodes)}")
        for x in nodes:
            ref, pin = _val(x, "ref", f"net {name}"), _val(x, "pin", f"net {name}")
            if ref not in board.parts:
                raise Error(f"net {name}: unknown part {ref} (pin {pin})")
            p = board.parts[ref]
            if pin not in p.typ.pins:
                raise Error(f"net {name}: {ref} ({p.typ.name}) has no pin {pin}")
            if (ref, pin) in used:
                raise Error(f"{ref} pin {pin} is in two nets: {used[ref, pin]} and {name}")
            used[ref, pin] = name
            pname, ptype = p.typ.pins[pin]
            func = plain(_val(x, "pinfunction", f"net {name}", pname))
            if func != pname:
                raise Error(f"net {name}: {ref} pin {pin} is {pname}, the node says {func}")
            given = _val(x, "pintype", f"net {name}", "")
            no_connect = given.endswith("+no_connect") or ptype == "no_connect"
            if given and given.removesuffix("+no_connect") != ptype:
                raise Error(f"net {name}: {ref} pin {pin} has type {ptype}, the node says {given}")
            if is_open:
                if not (name.startswith(f"unconnected-({ref}") and name.endswith(f"-Pad{pin})")):
                    raise Error(f"net {name}: name does not match its node {ref} pin {pin}")
                if given and not no_connect:
                    raise Error(f"net {name}: {ref} pin {pin} needs pintype {ptype}+no_connect")
            elif no_connect:
                raise Error(f"net {name}: {ref} pin {pin} is marked no_connect but is in a net")
            p.nets[pin] = None if is_open else name
        if not is_open and len(nodes) < 2:
            at = ", ".join(f"{_val(x, 'ref', name)} pin {_val(x, 'pin', name)}" for x in nodes) or "no pin"
            raise Error(f"net {name} has only one node ({at}): misspelled? An open pin is a net 'unconnected-(...)'")
    for ref, p in board.parts.items():
        missing = sorted(set(p.typ.pins) - set(p.nets), key=natural)
        if missing:
            raise Error(f"{ref} ({p.typ.name}): pin {', '.join(missing)} in no net")
        p.nets = {n: p.nets[n] for n in p.typ.pins}


def gal_open(board):
    """Signals of the GAL sources that have a pin but deliberately no wire."""
    return {n for p in board.parts.values() for n in p.props.get("GalOpen", "").split()}


def pruefe_gals(board):
    """Every pin of a GAL carries the net its .pld names and has the matching direction."""
    board.gals = {}
    for ref, p in board.parts.items():
        name = p.props.get("GalSource")
        if name is None:
            if p.typ.name.startswith("GAL_"):
                raise Error(f"{ref}: property GalSource missing")
            continue
        if not (gal.GAL / f"{name}.pld").is_file():
            raise Error(f"{ref}: GalSource {name}: no such .pld in {gal.GAL}")
        g, opened = gal.lade(name), p.props.get("GalOpen", "").split()
        alias = dict(a.split("=", 1) for a in p.props.get("GalAlias", "").split())
        if set(p.typ.pins) != {str(n) for n in range(1, 25)}:
            raise Error(f"{ref}: a GAL22V10 has the pins 1..24")
        for k, n in enumerate(g.pins, 1):
            pname, ptype = p.typ.pins[str(k)]
            if k in (12, 24):
                want_name, want_type, want_net = n, "power_in", GND if k == 12 else VCC
            else:
                want_name = n if n != "NC" else f"NC{k}"
                if k in g.out:
                    want_type = "open_collector" if k in g.oe else "output"
                else:
                    want_type = "input" if n != "NC" or k < 14 else "passive"
                want_net = None if n in opened or (n == "NC" and k > 13) else GND if n == "NC" else alias.get(n, n)
            where = f"{ref} pin {k} ({name}.pld: {n})"
            if pname != want_name:
                raise Error(f"{where}: pin is called {pname}, expected {want_name}")
            if ptype != want_type:
                raise Error(f"{where}: pin type {ptype}, expected {want_type}")
            if p.nets[str(k)] != want_net:
                raise Error(f"{where}: net {p.nets[str(k)] or '(open)'}, expected {want_net or '(open)'}")
        board.gals[ref] = name


def lese(text):
    root = parse(text)
    if _val(root, "version", "netlist") != "E":
        raise Error('netlist format version "E" expected')
    board = Board()
    board.sheets = _sheets(_one(root, "design", "netlist"))
    _components(root, board, _libparts(root))
    _nets(root, board)
    pruefe_gals(board)
    return board


def bau(path=None):
    """A fresh model of the board (the caller may change it)."""
    path = pathlib.Path(path or NETZ)
    try:
        return lese(path.read_text(encoding="ascii"))
    except (Error, gal.Error, OSError, UnicodeError) as e:
        raise Error(f"{path}: {e}") from None


def __getattr__(name):
    """SHEETS and GAL_OPEN of the netlist file, read on first use."""
    if name not in ("SHEETS", "GAL_OPEN"):
        raise AttributeError(name)
    b = bau()
    globals().update(SHEETS=b.sheets, GAL_OPEN=gal_open(b))
    return globals()[name]


# ---------------------------------------------------------------- command line
def zeigen(refs):
    b = bau()
    unknown = [r for r in refs if r not in b.parts]
    if unknown:
        raise Error(f"unknown part: {', '.join(unknown)}")
    for ref in refs or sorted(b.parts, key=natural):
        p = b.parts[ref]
        print(f"{ref}  {p.value}  [{p.typ.name}]  sheet {p.sheet}, block {p.block}" + (f": {p.text}" if p.text else ""))
        for n, (name, ty) in p.typ.pins.items():
            print(f"  {n:>3}  {name:10} {ty:15} {p.nets[n] or '-'}")


def main():
    if sys.argv[1:2] != ["zeigen"]:
        print(__doc__)
        return 0 if sys.argv[1:2] in (["-h"], ["--help"]) else 2
    try:
        zeigen(sys.argv[2:])
    except Error as e:
        print(f"netzliste.py: {e}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
