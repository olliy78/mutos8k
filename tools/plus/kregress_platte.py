"""Plan 71 T1: kregress sessions that start from the GIDE hard disk ("medium platte").

Only the disks that make a session slow move to the hard disk: root (with the swap area behind it, unit 4), /usr (unit 5) and /tmp
(unit 6).  /mnt and the floppies that tests change stay floppies, so raw transfers, mount and media changes are still tested there.
The hard disk units are block-for-block copies of the floppies the diskette session would use (26 x 128, MUTOS block layout), so
inode numbers, directory sizes and file contents stay what the tests expect.  After the run the blocks are written back onto the
floppy images: fetching the results and the host check of the file systems work as in a diskette session.

Differences to a diskette session that are visible in results: see kregress.platte_angleichen.
"""
import gzip
import os
import struct
import subprocess
import zlib

import cpa
import emu
import hdfs

BSIZE = 512
SPT = 26                    # 128 byte sectors per track
SKEW = 6                    # shift of the sector ids from track to track
BLOCKS = 76 * SPT // 4      # tracks 1..76: 494 blocks
UNIT = 16000                # blocks of a hard disk unit

EINHEITEN = {"root": 4, "usr": 5, "tmp": 6}        # floppy image <name>.hfe -> hard disk unit
LAUFWERKE = {4: "F", 5: "G", 6: "H"}               # CP/A drive of the unit (E: = CP/A)
# block device nodes for the mounts, added to /usr of the root copy (the root floppy has no mknod): name -> unit
KNOTEN = {"hdu": 5, "hdt": 6}
START = "start.img.gz"                             # the GIDE image the run starts from, in the folder of the boot


def _ort(l):
    """Offset of logical 128 byte sector l in a raw image of an 8 inch 26 x 128 floppy (emulator: Mutos8kDev)."""
    zyl, p = l // SPT, l % SPT
    platz = 2 * p if p < 13 else 2 * (p - 13) + 1
    return ((zyl + 1) * SPT + (platz + SKEW * zyl) % SPT) * 128


def _roh(abbild, ziel):
    subprocess.run([emu.binary("k1520disktool"), "save-as", abbild, ziel], check=True, capture_output=True)


def fs_lesen(abbild, arbeit):
    """-> the 494 blocks of the file system on the floppy image `abbild` (.hfe)."""
    img = os.path.join(arbeit, os.path.basename(abbild) + ".img")
    _roh(abbild, img)
    with open(img, "rb") as f:
        d = f.read()
    os.remove(img)
    return b"".join(d[_ort(l):_ort(l) + 128] for l in range(BLOCKS * 4))


def fs_schreiben(daten, abbild, arbeit):
    """The counterpart: put the blocks `daten` onto the floppy image `abbild`."""
    img = os.path.join(arbeit, os.path.basename(abbild) + ".img")
    _roh(abbild, img)
    with open(img, "rb") as f:
        d = bytearray(f.read())
    for l in range(BLOCKS * 4):
        d[_ort(l):_ort(l) + 128] = daten[l * 128:(l + 1) * 128]
    with open(img, "wb") as f:
        f.write(d)
    os.remove(abbild)
    _roh(img, abbild)
    os.remove(img)


class _Fs(hdfs.FS):
    """hdfs.FS over a block string in memory (the base reads a GIDE image in its constructor, which is not called)."""

    def __init__(self, d):
        self.d = d


def _inode(nr):
    return 2 * BSIZE + (nr - 1) * 64


def swap_knoten(daten):
    """/dev/swap of the root copy names the unit the kernel swaps to (ps reads swapped processes through it)."""
    d = bytearray(daten)
    o = _inode(_Fs(daten).walk()["/dev/swap"])
    d[o + 12:o + 15] = bytes((0, 4, EINHEITEN["root"]))
    return bytes(d)


def knoten_anlegen(daten, ordner, knoten):
    """New block device nodes {name: unit} (major 4) in the directory `ordner` -> the changed blocks.  Takes free inodes (mode 0)
    and unused room of the directory's last block: no block of the file system is allocated.  The inodes are the highest free
    ones that are not in the superblock's cache of free inodes, so the guest hands out the same inodes as on the floppy."""
    d = bytearray(daten)
    fs = _Fs(daten)
    nr = fs.walk()[ordner]
    _, _, groesse, adr = fs.inode(nr)
    isize, = struct.unpack_from(">H", daten, BSIZE)
    # filsys (big endian): s_ninode at 208, s_inode[100] behind it, s_tinode (number of free inodes) at 422
    ninode, = struct.unpack_from(">H", daten, BSIZE + 208)
    cache = set(struct.unpack_from(">%dH" % ninode, daten, BSIZE + 210))
    frei = (i for i in range((isize - 2) * 8, 2, -1) if i not in cache and fs.inode(i)[0] == 0)
    for name, unit in knoten.items():
        i = next(frei)
        o = _inode(i)
        struct.pack_into(">HHHHI", d, o, 0o060000 | 0o600, 1, 0, 0, 0)
        d[o + 12:o + 51] = bytes((0, 4, unit)) + bytes(36)
        if not 0 < groesse % BSIZE <= BSIZE - 16:
            raise RuntimeError("directory %s: no room in its last block" % ordner)
        struct.pack_into(">H14s", d, adr[groesse // BSIZE] * BSIZE + groesse % BSIZE, i, name.encode("ascii"))
        groesse += 16
        struct.pack_into(">I", d, _inode(nr) + 8, groesse)
    tinode, = struct.unpack_from(">H", d, BSIZE + 422)
    struct.pack_into(">H", d, BSIZE + 422, tinode - len(knoten))
    return bytes(d)


def lba(einheit, bn):
    """Sector of block bn of hard disk unit 4..7 (head 1..4 of the GIDE drive)."""
    return ((bn // 32) * 16 + einheit - 3) * 63 + bn % 32


def konfig(com):
    """M8KBOOT.COM (patch block M8KCFG): the units 4..6 on their drives, root unit 4; the operator mask stays (the script swaps the
    floppies in at its prompt, as for a diskette root)."""
    i = com.find(b"M8KCFG")
    b = bytearray(com[i:i + 128])
    for einheit, lw in LAUFWERKE.items():
        b[52 + einheit - 4] = ord(lw) - ord("A")
        b[56 + einheit - 4] = 4
    b[60] = EINHEITEN["root"]
    b[127] = (-sum(b[:127])) % 256
    return com[:i] + bytes(b) + com[i + 128:]


def bild_bauen(arbeit, basis=None):
    """<arbeit>/start.img.gz: the GIDE image with the copies of root.hfe, usr.hfe and tmp.hfe of `arbeit`; the rest of each
    unit (the swap area of the root) is cleared."""
    with gzip.open(basis or cpa.GIDE_PLATTE, "rb") as f:
        d = bytearray(f.read())
    for name, einheit in EINHEITEN.items():
        daten = fs_lesen(os.path.join(arbeit, name + ".hfe"), arbeit)
        if name == "root":
            daten = knoten_anlegen(swap_knoten(daten), "/usr", KNOTEN)
        daten = daten.ljust(UNIT * BSIZE, b"\0")
        for bn in range(UNIT):
            o = lba(einheit, bn) * BSIZE
            d[o:o + BSIZE] = daten[bn * BSIZE:(bn + 1) * BSIZE]
    with open(os.path.join(arbeit, START), "wb") as roh, gzip.GzipFile(filename="", mode="wb", compresslevel=1, fileobj=roh,
                                                                      mtime=0) as f:
        f.write(d)


def zurueckschreiben(arbeit):
    """After the run: the file systems of the units back onto root.hfe, usr.hfe, tmp.hfe; the GIDE images are deleted."""
    platte = os.path.join(arbeit, "platte.img.gz")
    try:
        d = hdfs.read_image(platte)
    except (OSError, EOFError, ValueError, zlib.error) as e:         # the emulator was killed while it wrote the image (hang)
        print("platte: %s not readable (%s): no results from the hard disk" % (platte, e), flush=True)
    else:
        for name, einheit in EINHEITEN.items():
            daten = b"".join(d[lba(einheit, bn) * BSIZE:(lba(einheit, bn) + 1) * BSIZE] for bn in range(BLOCKS))
            fs_schreiben(daten, os.path.join(arbeit, name + ".hfe"), arbeit)
    for n in (START, "platte.img.gz", "platte.img.gz~"):
        if os.path.exists(os.path.join(arbeit, n)):
            os.remove(os.path.join(arbeit, n))


_USR = "keys /etc/mount\\s/dev/rk1\\s/usr\\r"
_TMP = "keys /etc/mount\\s/dev/rk0\\s/tmp\\r\ng 30000000\n"


def skript(text):
    """The mounts of the debugger script: /tmp and /usr from the hard disk units.  Both nodes lie in /usr, so /tmp comes first."""
    if text.count(_USR) != 1 or text.count(_TMP) != 1:
        raise RuntimeError("platte: the mount lines of /usr and /tmp are not in the script")
    text = text.replace(_TMP, "")
    return text.replace(_USR, "keys /etc/mount\\s/usr/hdt\\s/tmp\\r\ng 30000000\nkeys /etc/mount\\s/usr/hdu\\s/usr\\r")
