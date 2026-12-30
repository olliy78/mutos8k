#!/usr/bin/env python3
"""The manual of the hard disk (plan 55): /usr/man, man(1), tmac.an and the terminal table tab37 of nroff.

The V7 pages are read from original/unix-v7 when the image is built (no copies in this tree); own pages lie in
mutos-plus/userspace/man/man?/.  Which pages go on the image follows from what is on the image: a man1/man8 page when a name of
its .SH NAME line is an installed program, a man2/man3 page when it is a symbol of libc.a/libm.a.

  manbau.py tab37     compile tab37.c with the MUTOS cc under m8krun -> fertig/tab37
  manbau.py pruefen   select and set all pages, report empty ones
"""
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "kernel"))
sys.path.insert(0, os.path.join(TOOLS, "plus"))
sys.path.insert(0, os.path.join(TOOLS, "disks"))
import pfade                                                        # noqa: E402

V7 = os.path.join(REPO, "original", "unix-v7", "usr")
PROGRAMMORTE = ("bin", "etc", "usr/bin", "v7/bin", "lib", "usr/lib", "usr/games", "m1/bin", "m1/etc")
# pages chosen by hand: they describe no program and no library symbol
FEST = {"man1": ("intro",), "man2": ("intro",), "man3": ("intro", "stdio", "end", "ctype"), "man4": ("mem", "null", "tty"),
        "man5": ("a.out", "ar", "core", "dir", "environ", "filsys", "group", "mtab", "passwd", "ttys", "types", "utmp"),
        "man8": ()}
# pages which only make sense with their program
MIT_PROGRAMM = {"man5": {"tp": "tp", "dump": "dump", "acct": "accton"}}
# pages of a shell builtin or of a program under another name on MUTOS-plus
AUCH = {"cd.1": "sh", "wait.1": "sh", "make.1": "vmake"}
HINWEIS = {"as.1": b".PP\nThis is the V7 page: it describes the assembler of the PDP-11, not the Z8000 assembler of MUTOS.\n",
           "adb.1": b".PP\nThis is the V7 page; details of the machine are those of the PDP-11, not of the Z8000.\n"}


def _man(*teile):
    return pfade.ort("userspace", "man", *teile)


def _lesen(p):
    with open(p, "rb") as f:
        return f.read()


def namen(text):
    """The names in front of the dash of the .SH NAME section."""
    m = re.search(rb"^\.SH +\"?NAME\"? *\n(.*?)^\.SH", text, re.S | re.M)
    if not m:
        return []
    zeile = re.sub(rb"^\.\w+ *", b"", m.group(1), flags=re.M).replace(b"\n", b" ")
    zeile = re.split(rb" *\\?\\-| +- ", zeile)[0]
    return [n for n in re.split(rb"[ ,]+", zeile.strip()) if n]


def symbole():
    """The external symbols of libc.a and libm.a without the leading underscore (at most 7 characters)."""
    import libcbau
    import objformat
    r = set()
    for teil in ("libc", "libm"):
        for m in objformat.Archiv.lesen(_lesen(libcbau.fertig_pfad(teil))).mitglieder:
            for s in m.objekt().syms:
                if s.typ & 0x20 and s.typ & 0x1F and s.name.startswith(b"_"):
                    r.add(s.name[1:].decode("latin-1"))
    return r


def quellen():
    """{"man1/cat.1": bytes}: the V7 pages, own pages replacing the V7 page of the same file name."""
    r = {}
    for teil in FEST:
        for wurzel in (os.path.join(V7, "man"), _man()):
            d = os.path.join(wurzel, teil)
            if os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    r[teil + "/" + f] = _lesen(os.path.join(d, f))
    return r


def auswahl(programme, syms=None):
    """-> ({"man1/cat.1": bytes}, {page: reason it is left out}) for the set of installed program names."""
    syms = symbole() if syms is None else syms
    ja, nein = {}, {}
    for pfad, text in sorted(quellen().items()):
        teil, datei = pfad.split("/")
        stamm = datei.rsplit(".", 1)[0]
        ns = [n.decode("latin-1") for n in namen(text)] or [stamm]
        ns.append(stamm)
        bedingt = MIT_PROGRAMM.get(teil, {}).get(stamm)
        if stamm in FEST[teil] or bedingt in programme or teil == "man1" and AUCH.get(datei) in programme:
            ok, grund = True, ""
        elif teil in ("man1", "man8"):
            ok, grund = any(n in programme for n in ns), "no such program on the image"
        elif teil in ("man2", "man3"):
            ok, grund = any(n[:7] in syms for n in ns), "not in libc.a/libm.a"
        else:
            ok, grund = False, "device or format MUTOS does not have"
        if ok:
            ja[pfad] = text
        else:
            nein[pfad] = grund
    return ja, nein


def einsetzen(text, vorhanden):
    """.so of a header which is not on the image: its MUTOS (else V7) text is put into the page."""
    def ersatz(m):
        ziel = m.group(1).decode("latin-1").lstrip("/")
        if ziel in vorhanden:
            return m.group(0)
        name = ziel.split("/")[-1]
        for p in (pfade.ort("kernel", "h", name), os.path.join(V7, ziel[len("usr/"):])):
            if os.path.isfile(p):
                kopf = b"".join(z + b"\n" if not z.startswith((b".", b"'")) else b"\\&" + z + b"\n"
                                for z in _lesen(p).replace(b"\\", b"\\e").splitlines())
                return kopf
        raise ValueError(".so %s: no such header" % ziel)
    return re.sub(rb"^\.so +(\S+) *\n", ersatz, text, flags=re.M)


def formatieren(seiten, inhalt):
    """{"man1/cat.1": source} -> {page: output of nroff -man}; inhalt(path) reads a file of the image.  Set under m8krun (EM256 memory model) and kept in
    mutos-plus/arbeit/man/ under the hash of everything which goes in.  A message of nroff is an error.

    Why preformatted pages at all (plan 55 M6): the nroff of the MUTOS disks dies with SIGSEGV on the EM1024 kernel as soon as
    a page of the manual is longer than one sheet, and setting a page takes long on the machine."""
    import concurrent.futures
    import hashlib
    import subprocess
    import tempfile
    sys.path.insert(0, os.path.join(TOOLS, "m8krun"))
    import m8krun
    q = {"usr/bin/nroff": inhalt("usr/bin/nroff"), "usr/lib/tmac/tmac.an": _lesen(os.path.join(V7, "lib", "tmac", "tmac.an")),
         "usr/lib/term/tab37": _lesen(_man("fertig", "tab37"))}
    for t in seiten.values():                                # headers of the image which pages include
        for z in re.findall(rb"^\.so +(\S+)", t, re.M):
            ziel = z.decode("latin-1").lstrip("/")
            q[ziel] = inhalt(ziel)
    h = hashlib.sha256()
    for n, b in sorted(q.items()) + sorted(seiten.items()):
        h.update(("%s %d\n" % (n, len(b))).encode() + b)
    cache = os.path.join(REPO, "mutos-plus", "arbeit", "man", h.hexdigest()[:16])
    if all(os.path.isfile(os.path.join(cache, p)) for p in seiten):
        return {p: _lesen(os.path.join(cache, p)) for p in seiten}
    prog = m8krun.programm()
    with tempfile.TemporaryDirectory(prefix="man_") as root:
        for n, b in list(q.items()) + [("usr/man/" + p, t) for p, t in seiten.items()]:
            z = os.path.join(root, n)
            os.makedirs(os.path.dirname(z), exist_ok=True)
            with open(z, "wb") as f:
                f.write(b)
        os.chmod(os.path.join(root, "usr", "bin", "nroff"), 0o755)
        os.makedirs(os.path.join(root, "tmp"))

        def eine(p):
            r = subprocess.run([prog, "-r", root, "--em256", "--time", "536457600", "/usr/bin/nroff", "-man", p],
                               cwd=os.path.join(root, "usr", "man"), stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=300)
            if r.returncode or r.stderr.strip() or b"Cannot " in r.stdout[:200] or len(r.stdout) < 100:
                raise ValueError("nroff -man %s: status %d, %r" % (p, r.returncode, (r.stderr or r.stdout)[-300:]))
            return p, r.stdout

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            aus = dict(ex.map(eine, sorted(seiten)))
    for p, b in aus.items():
        z = os.path.join(cache, p)
        os.makedirs(os.path.dirname(z), exist_ok=True)
        with open(z + ".%d" % os.getpid(), "wb") as f:
            f.write(b)
        os.replace(z + ".%d" % os.getpid(), z)
    return aus


def dateien(pfade_abbild, inhalt):
    """pfade_abbild: {path on the image: executable file?}, inhalt(path) reads a file of the image -> {path: (bytes, mode)} of the
    manual (sources man?, set pages cat?) and man(1)."""
    programme = {p.rsplit("/", 1)[1] for p, x in pfade_abbild.items()
                 if x and "/" in p and p.rsplit("/", 1)[0] in PROGRAMMORTE}
    programme.add("man")
    r = {"usr/bin/man": (_lesen(_man("man.sh")), 0o755),
         "usr/lib/tmac/tmac.an": (_lesen(os.path.join(V7, "lib", "tmac", "tmac.an")), 0o644),
         "usr/lib/term/tab37": (_lesen(_man("fertig", "tab37")), 0o644)}
    seiten = {p: einsetzen(t, pfade_abbild) + HINWEIS.get(p.split("/")[1], b"") for p, t in auswahl(programme)[0].items()}
    for pfad, text in seiten.items():
        r["usr/man/" + pfad] = (text, 0o644)
    for pfad, text in formatieren(seiten, inhalt).items():
        r["usr/man/cat" + pfad[3:]] = (re.sub(rb"\n{3,}", b"\n\n", text), 0o644)
    return r


def tab37():
    import tempfile
    import hostbau
    with tempfile.TemporaryDirectory(prefix="tab37_") as tmp:
        r = hostbau.programm_test(tmp, {"tmp/tab37.c": _lesen(_man("tab37.c"))},
                                  ["cc -c tab37.c && strip tab37.o"], ["tab37.o"], [])
    os.makedirs(_man("fertig"), exist_ok=True)
    with open(_man("fertig", "tab37"), "wb") as f:
        f.write(r["tab37.o"])
    print("fertig/tab37: %d bytes" % len(r["tab37.o"]))
    return 0


def abbild_pfade(em1024=True):
    """The programs of the hard disk root -> ({path: executable file?}, file system); em1024: with those of plan 71 E2 which
    come with the EM1024 supplements."""
    import bau_wurzel_platte as W
    fs = W.Dateisystem(W.FSIZE)
    W.fuellen(fs, {}, ausgabe=lambda *a: None)
    W.grossprog(fs)
    if em1024:
        W.grossprog(fs, em1024=True)
    return W.programmpfade(fs), fs


def pruefen():
    pfade_abbild, fs = abbild_pfade()
    d = dateien(pfade_abbild, lambda p: fs.inodes[fs.pfade[p]]["data"])
    seiten = {p[len("usr/man/"):]: t for p, (t, _m) in d.items() if p.startswith("usr/man/man")}
    schlecht = 0
    for p in sorted(seiten):
        sichtbar = re.sub(rb".\x08", b"", d["usr/man/cat" + p[3:]][0])
        if len(sichtbar.split()) < 10 or b"NAME" not in sichtbar and not p.endswith("intro"):
            print("%s: %d words" % (p, len(sichtbar.split())))
            schlecht += 1
    print("%d pages, %d bytes of source, %d bytes set, %d blocks with man, tmac.an and tab37; %d bad" %
          (len(seiten), sum(len(t) for t in seiten.values()), sum(len(t) for p, (t, _m) in d.items() if "/cat" in p),
           sum((len(t) + 511) // 512 for t, _m in d.values()), schlecht))
    return 1 if schlecht else 0


def main(argv):
    if argv[1:] == ["tab37"]:
        return tab37()
    if argv[1:] == ["pruefen"]:
        return pruefen()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
