"""Host reader of the V7 file systems on a GIDE disk image (plan 51, plan 67); stdlib only.

FS(image, head) reads the unit on drive head `head` (E: = 0, F: = 1, G: = 2) of a .img.gz; used to fetch results of a guest run
(tools/plus/hdrun.py) and as the second, independent judge of the guest tools in the tests.
"""
import gzip
import hashlib
import struct

BLOCKS = 16000                      # blocks of a hard disk unit (mutoscpa type 4)
INODES = 5120                       # (isize 642 - 2) * 8, as mkfs and bau_wurzel_platte.py build the units


def lba(kopf, bn):
    """Sector of block bn of the GIDE drive on head `kopf`: 63 sectors per track, 16 heads."""
    return ((bn // 32) * 16 + kopf) * 63 + bn % 32


def read_image(pfad):
    with gzip.open(pfad, "rb") as f:
        return f.read()


class FS:
    """The V7 file system (big endian, 512 byte blocks) of the hard disk unit on head `kopf` (F: = 1) of a GIDE image."""

    def __init__(self, bild, kopf=1):
        d = read_image(bild)
        self.d = b"".join(d[lba(kopf, bn) * 512:lba(kopf, bn) * 512 + 512] for bn in range(BLOCKS))
        sb = self.block(1)
        self.isize, self.fsize, self.nfree = struct.unpack_from(">HIH", sb, 0)
        self.sfree = list(struct.unpack_from(">50I", sb, 8))
        self.tfree, = struct.unpack_from(">I", sb, 418)

    def block(self, n):
        return self.d[n * 512:n * 512 + 512]

    def inode(self, i):
        """-> (mode, nlink, size, 13 block addresses)."""
        o = 2 * 512 + (i - 1) * 64
        mode, nlink, _, _, size = struct.unpack_from(">HHHHI", self.d, o)
        return mode, nlink, size, [int.from_bytes(self.d[o + 12 + 3 * k:o + 15 + 3 * k], "big") for k in range(13)]

    def blocks(self, i):
        """-> (data blocks in file order, indirect blocks)."""
        mode, _, _, addr = self.inode(i)
        if mode & 0o170000 not in (0o100000, 0o040000):
            return [], []
        daten, ind = [b for b in addr[:10] if b], []

        def stufe(b, tiefe):
            ind.append(b)
            for e in struct.unpack(">128I", self.block(b)):
                if e:
                    daten.append(e) if tiefe == 1 else stufe(e, tiefe - 1)
        for t in (1, 2, 3):
            if addr[9 + t]:
                stufe(addr[9 + t], t)
        return daten, ind

    def data(self, i):
        return b"".join(self.block(b) for b in self.blocks(i)[0])[:self.inode(i)[2]]

    def entries(self, i):
        """-> [(ino, name, block, offset in the block)] of directory i."""
        daten = self.blocks(i)[0]
        aus = []
        for off in range(0, self.inode(i)[2], 16):
            b, o = daten[off // 512], off % 512
            ino, name = struct.unpack_from(">H14s", self.block(b), o)
            if ino:
                aus.append((ino, name.rstrip(b"\0").decode("latin-1"), b, o))
        return aus

    def walk(self):
        """-> {path: inode} of everything below the root."""
        aus, todo = {}, [("", 2)]
        while todo:
            pfad, i = todo.pop()
            for ino, name, _, _ in self.entries(i):
                if name in (".", ".."):
                    continue
                p = pfad + "/" + name
                aus[p] = ino
                if ino <= INODES and self.inode(ino)[0] & 0o170000 == 0o040000:
                    todo.append((p, ino))
        return aus

    def snapshot(self):
        """-> {path: (mode, size, hash of the content)}; directories without content."""
        aus = {}
        for p, i in self.walk().items():
            mode, _, size, _ = self.inode(i)
            aus[p] = (mode, 0, "") if mode & 0o170000 == 0o040000 else (mode, size, hashlib.sha1(self.data(i)).hexdigest())
        return aus

    def chain(self):
        """The free list as [(block that holds the list, its entries)]; 1 = the super block."""
        wo, liste = 1, self.sfree[:self.nfree]
        while liste:
            yield wo, liste
            wo = liste[0]
            if not wo:
                return
            n, = struct.unpack_from(">H", self.block(wo), 0)
            liste = list(struct.unpack_from(">50I", self.block(wo), 2))[:n]

    def free(self):
        return [b for _, l in self.chain() for b in l if b]

    def check(self):
        """Independent consistency check -> list of complaints (empty = consistent)."""
        aus, belegt, refs = [], {}, {}
        for i in range(2, INODES + 1):
            mode, nlink, _, _ = self.inode(i)
            if not mode:
                continue
            daten, ind = self.blocks(i)
            for b in daten + ind:
                if not self.isize <= b < self.fsize:
                    aus.append("bad block %d inode %d" % (b, i))
                elif b in belegt:
                    aus.append("block %d in inodes %d and %d" % (b, belegt[b], i))
                belegt[b] = i
            if mode & 0o170000 == 0o040000:
                for ino, _, _, _ in self.entries(i):
                    refs[ino] = refs.get(ino, 0) + 1
        for i in range(2, INODES + 1):
            mode, nlink, _, _ = self.inode(i)
            if (mode and refs.get(i, 0) != nlink) or (not mode and i in refs):
                aus.append("inode %d: mode %o, nlink %d, entries %d" % (i, mode, nlink, refs.get(i, 0)))
        frei = self.free()
        if len(frei) != len(set(frei)):
            aus.append("duplicate blocks in the free list")
        rest = set(range(self.isize, self.fsize)) - set(belegt) - set(frei)
        if rest or set(frei) & set(belegt) or any(not self.isize <= b < self.fsize for b in frei):
            aus.append("free list: %d missing, %d in use, list of %d" % (len(rest), len(set(frei) & set(belegt)), len(frei)))
        return aus
