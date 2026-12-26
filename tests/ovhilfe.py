"""Shared helper of tests/test_plus_vi.py and test_plus_hack.py (plan 68 M5): operate a full screen program in the guest.

The programs are E831 files: they need a kernel that runs them, named by $K1520_E831_KERNEL (em1024+mapper); without it
the guest tests are skipped.  The program itself comes from $K1520_E831_BIN/<name> (a finished build) or is built in the
guest first (tools/userspace/ovbau.py, about an hour)."""
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT

for _p in ("tools/plus", "tools/userspace"):
    sys.path.insert(0, str(PROJECT_ROOT / _p))

QUELLEN = PROJECT_ROOT / "mutos-plus" / "userspace" / "em1024"


def kern():
    k = os.environ.get("K1520_E831_KERNEL")
    if not k:
        pytest.skip("no kernel with E831 yet: set K1520_E831_KERNEL")
    return k


def programm(name, arbeit):
    d = os.environ.get("K1520_E831_BIN")
    if d:
        with open(os.path.join(d, name), "rb") as f:
            return f.read()
    import ovbau
    erg = ovbau.bauen([name], os.path.join(arbeit, "bau"))
    assert erg.get(name), erg
    return erg[name]


def bedienen(arbeit, kernel, dateien, ausfuehrbar, schritte, rueck):
    """Boot, log in, sh; then for every (keys, pattern) of `schritte` type the keys and wait for the pattern on the
    screen.  A pattern often shows up while the program is still starting or drawing; a full screen program discards
    typed characters when it sets the terminal (TIOCSETA flushes the input), so about 40 guest seconds pass before the
    screen is taken and the next keys are typed.  The cursor position shows as "." on the screen.  Ends with sync.  -> (list of 24-line screens, one per step; {name of /tmp: bytes|None})."""
    import cpa
    import hdfs
    import hdrun
    os.makedirs(arbeit, exist_ok=True)
    zusatz = {p: (d, 0o755 if p in ausfuehrbar else 0o644) for p, d in dateien.items()}
    bild = os.path.join(arbeit, "platte.img.gz")
    hdrun.BAU.bauen(bild, None, zusatz=zusatz, ausgabe=lambda *a: None)
    zeilen = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "login:" 1800000000', "g 10000000", "keys root\\r",
              "g 200000000", "keys sh\\r", "g 20000000",
              "keys TERM=console;export\\sTERM;PATH=/bin:/usr/bin:.;cd\\s/tmp\\r", "g 50000000"]
    for tasten, muster in schritte:
        zeilen += ["keys " + tasten.replace(" ", "\\s"), 'gscreen "%s" 3000000000' % muster, "g 100000000", "screen"]
    zeilen += ["keys sync;sync;echo\\sOV-END\\r", 'gscreen "OV-END" 600000000', "g 100000000"]
    log, haenger = hdrun.emulate(arbeit, zeilen, bild, hdrun.boot_disk(arbeit, kernel), 7200, em="em1024+mapper")
    schirme = cpa.schirme(log)
    if schirme:     # the CP/A BIOS writes its clock into the right end of the first screen line
        schirme = [[re.sub(r"\s*\d\d:\d\d:\d\d$", "", z) if i == 0 else z for i, z in enumerate(s)] for s in schirme]
    assert not haenger, (haenger, cpa.schirm(log))
    fs = hdfs.FS(bild, 1)
    baum = fs.walk()
    erg = {n: fs.data(baum["/tmp/" + n]) if "/tmp/" + n in baum else None for n in rueck}
    os.remove(bild)
    return schirme[-len(schritte):], erg
