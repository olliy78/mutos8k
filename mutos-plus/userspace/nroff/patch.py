#!/usr/bin/env python3
"""mutos-plus nroff (plan 71 E3b): the nroff of the MUTOS disk "nroff" with the wrong code of the c1 fault (plan 71 A2,
stale register wish of a call result) patched out.  There is no reconstructed source of nroff, so this is a binary patch.

  python3 -I patch.py ORIGINAL RESULT
  python3 -I patch.py --ablegen ORIGINAL   (into fertig/nroff.bin with nroff.quelle: hash of this script and of the result)

Fault (measured): digram()/dilook() take the result of maplow() from r2 but the code behind the call multiplies r3, and in
`val *= dilook(..)' r3 = val is loaded before the call that destroys it.  Effect: wrong hyphenation points and, with the
memory protection of the EM1024, SIGSEGV on pages longer than one sheet.
"""
import hashlib
import os
import sys

# address in text -> (bytes of the original, bytes of the patched program), same length
STELLEN = [
    # t[maplow(a)-'a'][..]: the result of maplow() is in r2, the multiplication takes r3
    (0x62fc, "1902000d a132 a1c3 2104ffff b33b0400", "a123 1902000d a132 a1c3 b339ffff 8d07"),
    # val *= dilook(..): r3 = val is loaded before the call and destroyed by it
    (0x624c, "a9f5 93f2 19f2 a9f1", "a9f5 a1c3 9922 8d07"),
    (0x6266, "a9f5 93f2 19f2 a9f1", "a9f5 a1c3 9922 8d07"),
    (0x6282, "a9f5 93f2 19f2 a9f1", "a9f5 a1c3 9922 8d07"),
]
KOPF = 16       # a.out header in front of the text
# sha256 of the nroff on the disk "nroff" (a5120_mutos8000_nroff_mfm.hfe, bin/nroff)
ORIGINAL = "2cb4af44bfe23292eb7911c3bd1f30ea2e07156b805d7482f04c27f24e2c5d6a"


def patch(daten):
    """bytes of the original nroff -> bytes of the patched one; ValueError when a place does not hold the expected code"""
    d = bytearray(daten)
    for adr, alt, neu in STELLEN:
        a, n = bytes.fromhex(alt.replace(" ", "")), bytes.fromhex(neu.replace(" ", ""))
        ist = bytes(d[KOPF + adr:KOPF + adr + len(a)])
        if len(a) != len(n) or ist != a:
            raise ValueError("unexpected code at %04x: %s" % (adr, ist.hex()))
        d[KOPF + adr:KOPF + adr + len(n)] = n
    return bytes(d)


def lesen():
    """-> the checked-in fertig/nroff.bin; SystemExit when it does not belong to this script"""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fertig")
    with open(os.path.join(d, "nroff.bin"), "rb") as f:
        b = f.read()
    with open(os.path.join(d, "nroff.quelle")) as f, open(os.path.abspath(__file__), "rb") as s:
        if f.read().split() != [hashlib.sha256(s.read()).hexdigest(), hashlib.sha256(b).hexdigest()]:
            raise SystemExit("nroff: fertig/ is stale: patch.py --ablegen ORIGINAL")
    return b


def ablegen(original):
    """patch the file `original` into fertig/"""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fertig")
    with open(original, "rb") as f:
        b = patch(f.read())
    with open(os.path.join(d, "nroff.bin"), "wb") as f:
        f.write(b)
    with open(os.path.join(d, "nroff.quelle"), "w") as f, open(os.path.abspath(__file__), "rb") as s:
        f.write("%s %s\n" % (hashlib.sha256(s.read()).hexdigest(), hashlib.sha256(b).hexdigest()))


def main(argv):
    if len(argv) == 2 and argv[0] == "--ablegen":
        ablegen(argv[1])
        return 0
    if len(argv) != 2:
        print("usage: patch.py ORIGINAL RESULT", file=sys.stderr)
        return 2
    with open(argv[0], "rb") as f:
        b = patch(f.read())
    with open(argv[1], "wb") as f:
        f.write(b)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
