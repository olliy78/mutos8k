"""The tools of the EM1024 pipeline that no other test runs: the commands of systemlauf.py, the search of umlegen.cpp, and that
em1024mmu/doc/werkzeuge.md names every tool.  Host only, no emulator, no KiCad."""
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
W = ROOT / "tools" / "em1024"
sys.path.insert(0, str(W))
import systemlauf  # noqa: E402

GUT = "Netzschatten: zyklen=9 abweichungen=0 konflikte=0 schwingt=0\n  Zeiten x: 3 Zyklen mit Zeiten, 0 Orte mit Verletzung"


def zeigen(*args):
    r = subprocess.run([sys.executable, "-I", str(W / "systemlauf.py"), "/x", "--nur-zeigen", *args], capture_output=True, text=True, check=True)
    return dict(z.split(": ", 1) for z in r.stdout.splitlines())


def test_systemlauf_commands():
    z = zeigen("--mhz", "4,8", "--k0", "/k")
    assert len([n for n in z if n.startswith("mutos-")]) == 6
    assert len([n for n in z if n.startswith("k0-")]) == 2 * 2 * 6 and not any("k0-em256" in n for n in z)
    assert "--em em256 --bestueckung em256 --mhz 8" in z["mutos-em256-8"]
    assert "--em-mhz 8 --em-schatten=bestueckung=voll4m,zufall" in z["k0-voll4m-8-8"] and ",mhz=8'" in z["k0-voll4m-8-8"]
    assert "mhz=" not in z["k0-voll-4-8"] and "bestueckung" not in z["k0-voll-4-8"]


def test_systemlauf_groups_hold_every_work_test_once():
    n = sorted(int(x) for g in systemlauf.GRUPPEN.split(":") for x in g.split(","))
    assert n == list(range(1, 15))


@pytest.mark.parametrize("text, gut", [(GUT, True), (GUT.split("\n")[0], True), (GUT.replace("abweichungen=0", "abweichungen=1"), False),
                                       (GUT.replace(" 0 Orte", " 10 Orte"), False), (GUT + " abgebrochen", False)])
def test_systemlauf_report(text, gut):
    assert systemlauf.sauber(text) is gut


# Net 0 has to cross a wall of tracks of net 1 on both layers; the strips above and below it are closed (BAN).
WAND = [(1, l, 20, 4, 20, 36, .125, -1, .125) for l in (1, 2)]
PADS = [(0, 3, 10, 20, 10, 20, .8, -1, .8, 0, -1), (0, 3, 30, 20, 30, 20, .8, -1, .8, 0, -1), (1, 3, 20, 4, 20, 4, .8, -1, .8, 0, -1), (1, 3, 20, 36, 20, 36, .8, -1, .8, 0, -1)]

BAN = [(0, 0, 40, 3.5), (0, 36.5, 40, 40)]


@pytest.fixture(scope="module")
def exe(tmp_path_factory):
    e = tmp_path_factory.mktemp("umlegen") / "umlegen"
    subprocess.run(["g++", "-std=c++17", "-O1", "-o", e, W / "layout" / "umlegen.cpp"], check=True)
    return e


def umlegen(exe, tmp_path, soft):
    ein, aus = tmp_path / "in", tmp_path / "out"
    items = PADS + [(*w, soft, i) for i, w in enumerate(WAND)]
    ein.write_text("\n".join(" ".join(map(str, z)) for z in [(40, 40, 2, len(items), 0, len(BAN)), *items, *BAN, (0, 1)]) + "\n")
    r = subprocess.run([exe, ein, aus, "20", ".3", "20", "2"], capture_output=True, text=True, check=True)
    return r.stderr, aus.read_text().splitlines()


def test_umlegen_takes_up_and_routes_again(exe, tmp_path):
    log, out = umlegen(exe, tmp_path, 1)
    assert "stays" not in log and "gives up" not in log
    assert any(z.startswith("DEL") for z in out)
    assert any(z.startswith("SEG 0") for z in out)


def test_umlegen_leaves_fixed_tracks(exe, tmp_path):
    log, out = umlegen(exe, tmp_path, 0)
    assert "net 0 stays in 2 pieces" in log and out == []


def test_every_tool_is_documented():
    text = (ROOT / "em1024mmu" / "doc" / "werkzeuge.md").read_text(encoding="utf-8")
    fehlt = [p.name for d in (W, W / "layout") for p in sorted(d.iterdir()) if p.suffix in (".py", ".cpp") and f"`{p.name}`" not in text]
    assert fehlt == []
