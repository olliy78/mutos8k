"""Plan 71 B: `as` counts the address word of `ldm addr,rN,#n`, `cc` names the signal that killed a pass.

  guest   test_gast_werkzeuge   one hard disk session (EM256): the delivered `as` (userspace/em1024/e810/fertig) assembles
                                the store forms of ldm (address, address+offset, indexed, based) and the linked program runs;
                                the delivered `cc` names signal and core dump of a pass (c2 with signal 11, cpp with 9).
                                Control in the same session: /usr/bin/as and /usr/bin/cc of the MUTOS disks fail
                                (`ld: internal error`, no signal number).
Guest tests need the emulator and the CP/M tool chain (skipped without them).
"""
import pathlib
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import pfade  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402

gast = pytest.mark.gast
KERN = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p7"     # loads E810 files

LDM_S = r"""! m.s: every store form of ldm with an address word !
m_ module
$NONSEGMENTED
constant
	X	:= external
	G	:= global
	PR	:= procedure
	E	:= entry
	W	:= word
	A	:= array
X	_res	A[10 W];
G	_holen	PR
E
_holen:
	ld	r1,#11
	ld	r2,#22
	ldm	_res,r1,#2
	ldm	_res+4,r1,#2
	ld	r3,#8
	ldm	_res(r3),r1,#2
	dec	r15,#8
	ldm	%0004(r15),r1,#2
	ld	r0,%0004(r15)
	ld	_res+12,r0
	ld	r0,%0006(r15)
	ld	_res+14,r0
	inc	r15,#8
	jr	zz1
	ld	_res+16,#1
zz1:
	ld	_res+18,#33
	ret
end _holen
end m_
"""

LDM_C = r"""
int res[10];
main()
{
	int i;

	holen();
	for (i = 0; i < 10; i++)
		printf("%d ", res[i]);
	printf("\n");
}
"""

KILL_C = "main()\n{\n\tkill(getpid(), %d);\n\tpause();\n}\n"


@gast
def test_gast_werkzeuge(tmp_path):
    _need()
    from test_plus_e810 import _werkzeug
    hdrun = _werkzeug()
    if not KERN.is_file():
        pytest.skip("needs %s" % KERN)
    fertig = pathlib.Path(pfade.ort("userspace", "em1024", "e810", "fertig"))
    dateien = {"b/asn": (fertig / "as.bin").read_bytes(), "b/ccn": (fertig / "cc.bin").read_bytes(), "b/m.s": LDM_S,
               "b/c.c": LDM_C, "b/k11.c": KILL_C % 11, "b/k9.c": KILL_C % 9, "b/x.c": "main()\n{\n}\n"}
    link = "/usr/bin/ld -X /usr/lib/crt0.o -o p c.o m.o -lc"
    weiter = " || cat /dev/null"
    befehle = [
        "cd /b && cc -c c.c >/tmp/c.log 2>&1", "/b/asn -u -o m.o m.s >/tmp/as.log 2>&1", link + " >/tmp/ld.log 2>&1" + weiter,
        "./p >/tmp/p.log 2>&1" + weiter, "rm -f p m.o", "as -u -o m.o m.s >/tmp/as0.log 2>&1",
        link + " >/tmp/ld0.log 2>&1" + weiter,
        "cc -o /tmp/k11 k11.c >/tmp/k.log 2>&1 && cc -o /tmp/k9 k9.c >>/tmp/k.log 2>&1", "cp /tmp/k11 /usr/lib/c2",
        "/b/ccn -O -c x.c >/tmp/new11.log 2>&1" + weiter, "cc -O -c x.c >/tmp/old11.log 2>&1" + weiter,
        "cp /tmp/k9 /usr/lib/cpp", "/b/ccn -c x.c >/tmp/new9.log 2>&1" + weiter,
    ]
    rueck = ["as.log", "ld.log", "p.log", "ld0.log", "new11.log", "old11.log", "new9.log"]
    erg = hdrun.lauf(str(tmp_path / "lauf"), dateien, befehle, rueck, ausfuehrbar=("b/asn", "b/ccn"), programme=False,
                     frist=20_000_000_000, kernel=str(KERN))
    t = {n: (erg[n] or b"").decode("latin-1") for n in rueck}
    assert not t["as.log"] and not t["ld.log"], t
    assert t["p.log"] == "11 22 11 22 11 22 11 22 0 33 \n", t
    assert "internal error: symbol not found" in t["ld0.log"], t
    assert "Fatal error in /usr/lib/c2: signal 11, core dumped\n" in t["new11.log"], t
    assert "Fatal error in /usr/lib/cpp: signal 9\n" in t["new9.log"], t
    assert "Fatal error in /usr/lib/c2" in t["old11.log"] and "signal" not in t["old11.log"], t
