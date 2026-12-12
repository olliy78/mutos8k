"""w9dfs: read a MUTOS 8000 disk image on the host (metadata via the DiskTool, superblock/root inode from the raw image).

Used by w9d.py (table of the original disks, comparison of the new disks against them).  Nothing is written here.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import emu  # noqa: E402


def dt():
    return emu.binary("k1520disktool")


def run(*a, ok=False):
    r = subprocess.run([str(x) for x in a], capture_output=True)
    if r.returncode and not ok:
        raise RuntimeError("%s: %s" % (" ".join(str(x) for x in a[:3]), (r.stdout + r.stderr).decode("latin-1")))
    return r.stdout.decode("latin-1")


def modebits(s):
    """'-rwxr-sr-t' -> (type char, mode with setuid/setgid/sticky)"""
    t = s[0]
    m = 0
    for i, c in enumerate(s[1:10]):
        if c in "rwxstST":
            if c in "rwx" or c in "st":
                m |= 1 << (8 - i)
            if c in "sSt" or c == "T":
                m |= {2: 0o4000, 5: 0o2000, 8: 0o1000}[i]
    return t, m


def eintraege(img):
    """{path: dict(type, mode, nlink, uid, gid, size|None, rdev|None)} of every entry of the file system (from `ls -l`)."""
    out = run(dt(), "ls", img, "-l")
    d = {}
    for l in out.splitlines()[1:]:
        m = re.match(r"(\S{10})\s+(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(\d{4}-\d\d-\d\d \d\d:\d\d) (.+)$", l)
        if not m:
            continue
        ms, nl, uid, gid, size, mt, path = m.groups()
        t, mode = modebits(ms)
        e = dict(type=t, mode=mode, nlink=int(nl), uid=int(uid), gid=int(gid), size=None, rdev=None, mtime=mt)
        if "," in size:
            e["rdev"] = tuple(int(x) for x in size.split(","))
        else:
            e["size"] = int(size)
        d[path] = e
    return d


def blockraw(b, n):
    """512-byte block n of a raw 77x26x128 image (interleave 2, track skew 6, file system from cylinder 1)."""
    out = b""
    for k in range(4):
        rel, pos = divmod(4 * n + k, 26)
        platz = 2 * pos if pos < 13 else 2 * (pos - 13) + 1
        sid = ((platz + 6 * rel) % 26) + 1
        o = (1 + rel) * 26 * 128 + (sid - 1) * 128
        out += b[o:o + 128]
    return out


def dmk_roh(b):
    """Raw 77x26x128 image bytes from a DMK image (single sided, 26 sectors of 128 bytes): used when `save-as x.img` refuses
    (Gap-Anhaenge after guest writes).  Sector R of cylinder C lands at C*26*128 + (R-1)*128."""
    ntrk, tlen = struct.unpack("<HH", b[1:3] + b[3:5])[0:2] if False else (b[1], struct.unpack("<H", b[2:4])[0])
    out = bytearray(77 * 26 * 128)
    for t in range(ntrk):
        base = 16 + t * tlen
        tr = b[base:base + tlen]
        for k in range(64):
            w = struct.unpack("<H", tr[2 * k:2 * k + 2])[0] & 0x3FFF
            if w == 0:
                break
            if tr[w] != 0xFE:
                continue
            c, h, r, n = tr[w + 1], tr[w + 2], tr[w + 3], tr[w + 4]
            d = next((x for x in range(w + 7, w + 60) if tr[x] in (0xFB, 0xF8)), None)
            if d is None or n != 0 or not 1 <= r <= 26:
                continue
            out[c * 26 * 128 + (r - 1) * 128:c * 26 * 128 + r * 128] = tr[d + 1:d + 129]
    return bytes(out)


def rohbild(img):
    """Raw image bytes of a disk image (via save-as .img, else via .dmk)."""
    t = tempfile.mkdtemp(prefix="w9dfs_")
    try:
        p = os.path.join(t, "x.img")
        r = subprocess.run([dt(), "save-as", img, p], capture_output=True)
        if r.returncode == 0:
            return open(p, "rb").read()
        p = os.path.join(t, "x.dmk")
        run(dt(), "save-as", img, p)
        return dmk_roh(open(p, "rb").read())
    finally:
        import shutil
        shutil.rmtree(t, ignore_errors=True)


def superblock(raw):
    s = blockraw(raw, 1)
    isize, fsize, nfree = struct.unpack(">HIH", s[:8])
    return dict(isize=isize, fsize=fsize, inodes=(isize - 2) * 8)


def inode(raw, n):
    b = blockraw(raw, 2 + (n - 1) // 8)
    o = ((n - 1) % 8) * 64
    mode, nl, uid, gid, size = struct.unpack(">HHHHI", b[o:o + 12])
    return dict(mode=mode, nlink=nl, uid=uid, gid=gid, size=size)


def holen(img, pfad, ziel):
    """Content of one file (bytes) via `get`."""
    os.makedirs(ziel, exist_ok=True)
    q = os.path.join(ziel, pfad)
    if os.path.exists(q):
        os.remove(q)
    run(dt(), "get", img, pfad, "--to", ziel)
    return open(q, "rb").read()


def alle_holen(img, ziel):
    """All regular files into ziel/ (one `get` per directory level is not possible: `get` takes patterns)."""
    for p, e in eintraege(img).items():
        if e["type"] == "-":
            holen(img, p, ziel)
