"""Command line of the user-space pipeline (library: uspace.py, doc: doc/userspace/pipeline.md).

  python3 -I tools/userspace/pipeline.py holen   NAME [--platte root --pfad etc/init]
  python3 -I tools/userspace/pipeline.py karte   NAME [--ablegen]          # map + listing + libc names + strings
  python3 -I tools/userspace/pipeline.py bau     NAME [--quelle V=FILE]... [--flags "-O -s"] [--asm] [--c2emu] [--xcc] [--libc alt]   (guest, minutes)
  MUTOS_SYSTEM=plus ... bau|alles NAME[,NAME...] --hd   # build on the GIDE hard disk, all in one session (plan 67 H4)
  Plan 72 H3: `bau` compiles under m8krun on the host for MUTOS-plus (same commands and tool disks as in the guest);
  mutos8000 builds in the guest unless --host is given; MUTOS_GASTBAU=1 forces the guest.
  python3 -I tools/userspace/pipeline.py vergleich NAME [--ist VARIANTE]   # report against the original
  python3 -I tools/userspace/pipeline.py xccalle [--nur A,B] [--ausgabe FILE]   # W10al: xcc regression over all xcc-identical programs
  python3 -I tools/userspace/pipeline.py alles   NAME [--quelle V=FILE]... # holen, karte, bau, vergleich
  MUTOS_SYSTEM=plus ... fertig NAME                        # store the built variant as the checked-in plus build (ps, pstat)
  python3 -I tools/userspace/pipeline.py --check [NAME]                    # host-side self test (no guest run)

Programs are listed in PROGRAMME (disk, path in the guest, default source, header directory).  The working directory is
userspace/NAME/work (ignored by git); --ablegen copies the map k.txt next to the sources (plan 66: listing NAME.lst,
NAME.namen, NAME.strings stay in work/; `karte NAME` makes them again in seconds).  Exit 77 when the emulator project or a disk is missing.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import re
import shutil
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import uspace as U   # noqa: E402

# name -> (disk, path in the guest, default source relative to the repo, header files relative to the repo).
# The MUTOS /usr/include lacks some V7 headers (utmp.h, setjmp.h ...); they are put next to the source on /mnt, which
# `cc -I/mnt` searches first -- so never list a header here that /usr/include has (it would shadow the MUTOS one).
V7INC = "original/unix-v7/usr/include/"
PROGRAMME = {
    # a directory as source = multi-file program: all *.c (alphabetical = V7 `cc *.o` link order), *.h travel along
    "sh": ("root", "bin/sh", "userspace/sh", [V7INC + "setjmp.h", V7INC + "sys/dir.h"]),
    "init": ("root", "etc/init", "userspace/init/init.c", [V7INC + "utmp.h", V7INC + "setjmp.h"]),
    "login": ("root", "bin/login", "userspace/login/login.c", [V7INC + "utmp.h"]),
    "getty": ("root", "etc/getty", "userspace/getty/getty.c", []),
    "mount": ("root", "etc/mount", "userspace/mount/mount.c", []),
    "umount": ("root", "etc/umount", "userspace/umount/umount.c", []),
    "sync": ("root", "bin/sync", "userspace/sync/sync.c", []),
    "cat": ("root", "bin/cat", "userspace/cat/cat.c", []),
    "stty": ("root", "bin/stty", "userspace/stty/stty.c", []),   # not V7: extended stty, doc/userspace/stty.md
    "date": ("root", "bin/date", "userspace/date/date.c", [V7INC + "sys/timeb.h", V7INC + "utmp.h"]),
    "ls": ("root", "bin/ls", "userspace/ls/ls.c", [V7INC + "sys/param.h", V7INC + "sys/dir.h"]),
    "chmod": ("cmd", "bin/chmod", "userspace/chmod/chmod.c", []),
    "kill": ("cmd", "bin/kill", "userspace/kill/kill.c", []),
    "cp": ("cmd", "bin/cp", "userspace/cp/cp.c", []),
    "ln": ("cmd", "bin/ln", "userspace/ln/ln.c", []),
    "echo": ("cmd", "bin/echo", "userspace/echo/echo.c", []),
    "pwd": ("cmd", "bin/pwd", "userspace/pwd/pwd.c", [V7INC + "sys/param.h", V7INC + "sys/dir.h"]),
    "rmdir": ("cmd", "bin/rmdir", "userspace/rmdir/rmdir.c", [V7INC + "sys/dir.h"]),
    "mkdir": ("cmd", "bin/mkdir", "userspace/mkdir/mkdir.c", []),
    "wc": ("cmd", "bin/wc", "userspace/wc/wc.c", []),
    "size": ("cmd", "bin/size", "userspace/size/size.c", []),
    "mkfs": ("cmd", "etc/mkfs", "userspace/mkfs/mkfs.c", [V7INC + "sys/" + h for h in ("param.h", "ino.h", "inode.h", "filsys.h", "fblk.h", "dir.h")]),
    "ncheck": ("cmd", "etc/ncheck", "userspace/ncheck/ncheck.c", [V7INC + "sys/param.h", V7INC + "sys/inode.h", V7INC + "sys/ino.h", V7INC + "sys/dir.h", V7INC + "sys/filsys.h", V7INC + "sys/fblk.h"]),
    "icheck": ("cmd", "etc/icheck", "userspace/icheck/icheck.c", [V7INC + "sys/param.h", V7INC + "sys/inode.h", V7INC + "sys/ino.h", V7INC + "sys/dir.h", V7INC + "sys/filsys.h", V7INC + "sys/fblk.h"]),
    "clri": ("cmd", "etc/clri", "userspace/clri/clri.c", [V7INC + "sys/ino.h"]),
    "mknod": ("cmd", "etc/mknod", "userspace/mknod/mknod.c", []),
    "dcheck": ("cmd", "etc/dcheck", "userspace/dcheck/dcheck.c",
               [V7INC + "sys/param.h", V7INC + "sys/inode.h", V7INC + "sys/ino.h", V7INC + "sys/dir.h",
                V7INC + "sys/filsys.h", V7INC + "sys/fblk.h"]),
    "df": ("cmd", "bin/df", "userspace/df/df.c", [V7INC + "sys/param.h", V7INC + "sys/filsys.h", V7INC + "sys/fblk.h"]),
    "rm": ("cmd", "bin/rm", "userspace/rm/rm.c", [V7INC + "sys/dir.h"]),
    "mv": ("cmd", "bin/mv", "userspace/mv/mv.c", [V7INC + "sys/dir.h"]),
    "od": ("cmd", "bin/od", "userspace/od/od.c", []),
    "who": ("cmd", "bin/who", "userspace/who/who.c", [V7INC + "utmp.h"]),
    "cmp": ("cmd", "bin/cmp", "userspace/cmp/cmp.c", []),
    "nm": ("cmd", "bin/nm", "userspace/nm/nm.c", []),
    "strip": ("cmd", "bin/strip", "userspace/strip/strip.c", []),
    "chown": ("cmd", "bin/chown", "userspace/chown/chown.c", []),
    "dd": ("cmd", "bin/dd", "userspace/dd/dd.c", []),
    "pr": ("cmd", "bin/pr", "userspace/pr/pr.c", []),
    "passwd": ("cmd", "bin/passwd", "userspace/passwd/passwd.c", []),
    "ar": ("cmd", "bin/ar", "userspace/ar/ar.c", []),
    "ed": ("cmd", "bin/ed", "userspace/ed/ed.c", [V7INC + "setjmp.h"]),
    "hex": ("cmd", "bin/hex", "userspace/hex/hex.c", []),   # not V7: doc/userspace/cmd_s3b5.md
    "convert": ("cmd", "bin/convert", "userspace/convert/convert.c",
                [V7INC + "sys/" + h for h in ("param.h", "ino.h", "filsys.h", "fblk.h", "dir.h")]),   # not V7: doc/userspace/cmd_s3b5.md
    "mt": ("bin", "mt", "userspace/mt/mt.c", []),   # not V7: doc/userspace/cmd_s5.md
    "tar": ("bin", "tar", "userspace/tar/tar.c", [V7INC + "sys/dir.h"]),   # not V7: doc/userspace/cmd_s5.md
    # adb: V7 sources + MUTOS changes (doc/userspace/wk_a1.md); the MUTOS /usr/include lacks sys/param.h, dir.h, reg.h, user.h and setjmp.h:
    # defs.h includes the kernel headers (kernel/h, measured layouts, flat next to the source) and V7 setjmp.h
    "adb": ("bin", "adb", "userspace/adb",
            ["kernel/h/" + h for h in ("types.h", "param.h", "dir.h", "reg.h", "user.h")] + [V7INC + "setjmp.h"]),
    "cc": ("usr", "bin/cc", "userspace/cc/cc.c", []),   # toolchain, holen/karte only: doc/userspace/wk_w0.md
    "ld": ("usr", "bin/ld", "userspace/ld/ld.c", []),   # toolchain, holen/karte only: doc/userspace/wk_w0.md
    "as": ("usr", "bin/as", "userspace/as", []),   # toolchain, linking skeleton: doc/userspace/wk_w7c.md
    "cpp": ("usr", "lib/cpp", "userspace/cpp", []),   # toolchain, holen/karte only: doc/userspace/wk_w0.md
    "c0": ("usr", "lib/c0", "userspace/c0", []),   # toolchain: doc/userspace/wk_w4.md
    "c1": ("usr", "lib/c1", "userspace/c1", []),   # toolchain: doc/userspace/wk_w6.md
    "c2": ("usr", "lib/c2", "userspace/c2", []),   # toolchain, holen/karte only: doc/userspace/wk_w0.md
    "ps": ("cmd", "bin/ps", "userspace/ps/ps.c", ["userspace/ps/mutosk.h", V7INC + "sys/dir.h"]),
    "pstat": ("cmd", "bin/pstat", "userspace/pstat/pstat.c", ["userspace/ps/mutosk.h", V7INC + "sys/dir.h"]),
}


# c2 rules that do NOT apply to a program.  sh: the plain `cc -O` build has the SAME text length as the original (16746 B) and
# 5249 of 5266 instructions equal without any rewriting, i.e. its c2 emits the usr c2's forms for R1, R2, R3, R4, R5, R7, R30
# (measured, doc/userspace/sh.md); only the small rules R11-R14 remain.
# ld: R32 (1 site, symreloc) and R43 (1 site, getfile) would add an XORB the original does not have (measured, doc/userspace/wk_w13.md)
C2_AUS = {"ld": {"R32", "R43"},
          "cpp": {"R42", "R2"},       # one site in dodef keeps `test r3`, doc/userspace/wk_w2.md; W10am: R2 (late deletion of a dead xorb) is off: the original keeps all 18 (xorb count 142 = model without R2)
          "c1": {"R%d" % k for k in range(1, 134)} | {"R5T"},   # W6 (2026-12-07): c1 was built by the shipped c2 itself (like c2, wk_w10an.md): ALL model rules off; the source forms (bitnum, bitop, cbranch, getree) carry the block layout
         "sh": {"R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R30", "R31", "R32", "R42", "R45", "R70"} | {"R%d" % k for k in range(17, 134)} | {"R15"},   # W10ar: ALL general rules off, only the sh group R11-R14, R16 (c2x letter H) fires in sh (measured over the 20 modules); R15 does not exist
         # od: R3 would put an XORB before the `jr` into the switch dispatch (`switch(*p++)` after `*p == '-'`); the original has none (1 site, measured)
         "od": {"R3"},
         # dd: R3 would put an XORB before the `jr` after `cp r2,#%30 ; jr nc` in number() (`switch(c)` dispatch at the end of the digit loop); the original has none (1 site, measured)
         "dd": {"R3"},
         # pr: `ld r11,r2 ; test r2` stays (R5's test form would give `test r11`, 4 sites, measured); R5's `ld DST,rA` form is still needed (1 site)
         "pr": {"R5T"},
         # df: the original has `CP mem,#k` (no R4) and `INC R15,#4 ; LD @R15,#0` (no R1): newer c2 forms for these two (4 sites, measured)
         "df": {"R1", "R4"},
         # rm: same newer c2 forms for R1/R4 (8 sites) and R5 (`i = b = getchar()` keeps `ld r2,r3 ; ld MEM,r3`, 2 sites; measured)
         "rm": {"R1", "R4", "R5"},
         # hex: the original keeps `xorb rhN,rhN` in the two char array copies (`pbuf[j] = obuf[j]`, `pascii[j] = ascii[j]`; 2 sites, measured)
         "hex": {"R2"},
         # convert: the original keeps `xorb rhN,rhN` before the byte stores in swab and l3tol (2 sites, measured)
         "convert": {"R2"},
         # ps, pstat: the shipped c2 form everywhere (all of R1-R76 off, measured: the plain cc -O output equals the original up to R77, doc/userspace/cmd_s3b4.md)
         "ps": {"R%d" % k for k in range(1, 77)}, "pstat": {"R%d" % k for k in range(1, 77)},
         # ed: R42 (`test MEM`) and R45 (`exts` before a switch/`% k` division) were measured on other programs; ed keeps `test r2` and the `xor r2,r2` of the switch hash (4 sites)
         # tar: only R92 (c2_emu_s tar=True applies nothing else, doc/userspace/cmd_s5.md): all other rules off, so that c2x gets only its R92 letter
         "tar": {"R%d" % k for k in range(1, 92)},
         # W10ag: c0 and cc are modelled by c2_c0_s (R130-R133) / c2_cc_s (R93-R96) ONLY (c2_emu_s c0=True / cc=True ignore the general rules), so c2x gets
         # no general letter for them (xpush/--auto gave c0 all letters and c2x applied R4 etc. where the model does not)
         # A1b: adb, like c1 and c2 (the shipped c2 built it): ALL model rules off (measured: with all general letters 42 of 85 functions G, wk_a1b.md)
         # A3: except R130 (`inc SP,#%A ; push` -> `inc SP,#%8 ; ld @SP,x`, c2x letter b of the variant c2xc0): the original has the merged form in unox (`exit(16)`
         # behind the 5-argument execl; the shipped c2's atoh knows no capital hex digit).  One site in adb (measured: the 12 functions equal with it, unox differs without).
         "adb": ({"R%d" % k for k in range(1, 134)} - {"R130"}) | {"R5T"},
         "c0": {"R%d" % k for k in range(1, 101)},
         # W10ah: for cc R93-R96 stay ON (c2x letter y, c2_cc_s); everything else is off
         "cc": {"R%d" % k for k in range(1, 101)} - {"R93", "R94", "R95", "R96"},
         "ed": {"R42", "R45"},
         # c2: the shipped c2 itself is built with the older stand.  R5 (`test`/`ld` forms), R7 (an `xorb` between `ldb` and `cp`), R32 (a repeated `xorb` in char range tests)
         # and R45 (`exts` before the output() hash switch) would each differ from the original (doc/userspace/wk_w5.md)
         # W10an: ALL c2 rules off.  The shipped c2's own output (cc -O) differs from the c2 listing only in the block layout of 4 functions (12 regions, mnemonic
         # comparison of c20.s/c21.s with c2.lst); every rule that was on made it worse: R1 (21 sites: the c2 merges `inc SP,#n ; push` everywhere), R2 (16 sites: it keeps
         # `xorb` before `ldb @rN,rlN`), R4 (`cp %4(R14),#1` stays), R3/R10/R32 (3 inserted `xorb` the original lacks), R7/R5/R45 as before (doc/userspace/wk_w10an.md)
         "c2": {"R%d" % k for k in range(1, 134)},
         # as: the yylex hash switch (`DIV RR2,#5`) keeps `xor r2,r2` as in c1/ed (doc/userspace/wk_w7f.md, wk_w7g.md)
         # W7i: R1 (`inc sp,#k ; ld @sp,x`), R2 (XORB before a byte store) and R4 (`cp MEM,#k` -> `ld r0,MEM ; cp r0,#k`) are not the
         # form of the original as: its listing keeps `inc r15,#2 ; ld @r15,x`, `xorb ; ldb @r2,rl4` and `cp MEM,#k` (doc/userspace/wk_w7i.md)
         # W7w: R3/R10/R32 (keep the second xorb behind a compare chain): the original as drops it at all 6 sites of the pattern (scan of as.lst);
         # R5 (`ld rA,rB ; test rB` -> `test rA`, `ld DST,rB` -> `ld DST,rA`): the original keeps `test r13` (secdir), `test r3` and
         # `ld yytchar,r3` (yylex, unput); R42 (`test MEM`): the original keeps `ld -14(fp),r3 ; test r3` in hashfind (as_hash.c) --
         # doc/userspace/wk_w7w.md
         "as": {"R1", "R2", "R4", "R45", "R3", "R10", "R32", "R5", "R42"}}
# ... and the reverse: R11-R14 were measured on sh only.  Applied to the other programs they break byte identity
# (measured after the us-sh merge: cat 4060/4072, login 9902/9904 B), so they are off for every program except sh.
C2_NUR_SH = {"R11", "R12", "R13", "R14", "R16"}
# W10af: R97-R100 were measured on ld only (c2_ld_s); off for every other program so that the c2x flags f h i j go to ld alone
C2_NUR_LD = {"R97", "R98", "R99", "R100"}
# W10ag: R130-R133 were measured on c0 only (c2_c0_s): off for every other program (c2x letters b l)
C2_NUR_C0 = {"R130", "R131", "R132", "R133"}
# W10ah: R93-R96 were measured on cc only (c2_cc_s): off for every other program (c2x letter y)
C2_NUR_CC = {"R93", "R94", "R95", "R96"}
# W10ak: R72-R76 were measured on convert only (c2_convert_s): off for every other program (c2x letter V)
C2_NUR_CV = {"R72", "R73", "R74", "R75", "R76"}
# W10al2: R80 stands for the ed-only rules R80-R89/R91 (c2_ed_s, c2x letter E): off for every other program
C2_NUR_ED = {"R80"}
# W10am: R101 stands for the cpp-only rules R101-R109, R111, R112 (c2_cpp_s, c2x letter P): off for every other program (R110 has no letter)
C2_NUR_CPP = {"R101"}
# W10ao: R48 and R62 fire only in c1, cmp and icheck (xccgap, W10u); c2x letter 1 (variant c2xc1): off for every other program
C2_NUR_C1 = {"R48", "R62", "R61", "R35", "R36", "R37", "R46", "R47", "R66", "R67", "R8", "R9"}
# W10ar: R49-R59 were measured on mkfs only (c2_mkfs_s): off for every other program; c2x letter M (variant c2xc1)
C2_NUR_MK = {"R%d" % k for k in range(49, 60)}
C2_MIT_C1 = ("c1", "cmp", "icheck", "dcheck", "dd", "getty")


def c2_aus(name):
    """Set of c2 rules switched off for program NAME."""
    return C2_AUS.get(name, set()) | (set() if name == "sh" else C2_NUR_SH) | (set() if name == "ld" else C2_NUR_LD) | (set() if name == "c0" else C2_NUR_C0 - {"R130"} if name == "adb" else C2_NUR_C0) | (set() if name == "cc" else C2_NUR_CC) | (set() if name == "convert" else C2_NUR_CV) | (set() if name == "ed" else C2_NUR_ED) | (set() if name == "cpp" else C2_NUR_CPP) | (set() if name in C2_MIT_C1 else C2_NUR_C1) | (set() if name == "mkfs" else C2_NUR_MK)


def pfad(name, *teile):
    return pfade.ort("userspace", name, *teile)


def arbeit_von(name, a):
    return os.path.abspath(a.arbeit) if a.arbeit else pfad(name, "work")


def info(name):
    if name not in PROGRAMME:
        raise SystemExit("unknown program %s (known: %s); add it to PROGRAMME" % (name, ", ".join(PROGRAMME)))
    return PROGRAMME[name]


def cmd_holen(name, a):
    platte, pf, _q, _h = info(name)
    platte, pf = a.platte or platte, a.pfad or pf
    k, raw = U.holen(arbeit_von(name, a), name, platte, pf)
    print("%s: text %d data %d bss %d syms %d entry %d flag %d; image %d B -> %s.raw" %
          (name, k[1], k[2], k[3], k[4], k[5], k[7], len(raw), name))


def laden(name, a):
    ar = arbeit_von(name, a)
    orig = os.path.join(ar, name + ".orig")
    if not os.path.isfile(orig):
        cmd_holen(name, a)
    with open(orig, "rb") as f:
        b = f.read()
    return ar, U.roh_von(b)


def hand_namen(name):
    """Hand-made names (userspace/NAME/namen.txt: `ADDR name` per line, # comments) for the map."""
    p = pfad(name, "namen.txt")
    erg = {}
    if os.path.isfile(p):
        for z in open(p):
            if z.strip() and not z.startswith("#"):
                t = z.split()
                erg[int(t[0], 16)] = t[1]
    return erg


def extra_karte(name):
    """userspace/NAME/karte_extra.txt: map lines (dwc/db/txt/kom ...) added verbatim, e.g. for jump tables."""
    p = pfad(name, "karte_extra.txt")
    return [z.rstrip("\n") for z in open(p) if z.strip() and not z.startswith("#")] if os.path.isfile(p) else []


def cmd_karte(name, a):
    ar, (k, raw) = laden(name, a)
    libc = None if a.ohne_libc else U.libc_archiv(ar)
    an = U.analysieren(ar, name, raw, k, libc, hand_namen(name), extra=extra_karte(name))
    print(an.stat.strip())
    print("libc matches: %d (%d unambiguous, strong)" % (len(an.namen), sum(1 for x in an.namen if "|" not in x[2] and not x[3])))
    print("functions (call targets): %d, strings in the data part: %d" % (len(an.funk), len(an.texte)))
    if a.ablegen:
        # plan 66: only the map k.txt is filed (input of libc_alt.py); listing, names and strings stay in work/ (made again by `karte`)
        for src, dst in ((name + ".k", "k.txt"),):
            p = os.path.join(ar, src)
            if os.path.isfile(p):
                shutil.copyfile(p, pfad(name, dst))
        print("filed in userspace/%s/" % name)
    return an


def quelle_lesen(p):
    """FILE -> text; DIRECTORY -> {file.c: text} in alphabetical order; the *.h of the directory go to `koepfe` (second value)."""
    p = pfade.ort(p) if not os.path.isabs(p) else p
    if not os.path.isdir(p):
        return open(p, encoding="latin-1").read(), {}
    dat, koepfe = U.Module(), {}
    # `link.txt` (optional): the modules (.c or .s) in link order, one name per line; without it all *.c alphabetically.
    # c1 needs it: atof.s (EPA code, not compilable by the guest cc) and the generated table module sit between c13 and libc.
    lt = os.path.join(p, "link.txt")
    # A line may carry the marker `noopt` (`as_y.c noopt`): that module is compiled WITHOUT -O (pure data modules; the shipped
    # c2 hangs on > ~10 KB of initialised data, doc/userspace/wk_w7e.md).  Default: all modules with the program's flags.
    zeilen = [z.split() for z in open(lt) if z.strip() and not z.startswith("#")] if os.path.isfile(lt) else None
    reihe = [z[0] for z in zeilen] if zeilen is not None else None
    ohne = {z[0] for z in zeilen if "noopt" in z[1:]} if zeilen else set()
    for f in sorted(os.listdir(p)):
        if f.endswith(".c") and reihe is None:
            dat[f] = open(os.path.join(p, f), encoding="latin-1").read()
        elif f.endswith(".h"):
            koepfe[f] = open(os.path.join(p, f), "rb").read()
    for f in reihe or []:
        dat[f] = open(os.path.join(p, f), encoding="latin-1").read()
    # a .c file that another .c of the directory #includes (cpp: cpy.c includes yylex.c, as in V7) is not a module of its own
    for f in list(dat):
        if any(('"%s"' % f) in t and re.search(r'^\s*#\s*include\s+"%s"' % re.escape(f), t, re.M) for g, t in dat.items() if g != f):
            koepfe[f] = dat.pop(f).encode("latin-1")
    dat.noopt = ohne & set(dat)
    return dat, koepfe


def quellen_lesen(name, a):
    """--quelle V=FILE (repeatable); default: the program's own source as variant `neu`."""
    _pl, _pf, q, h = info(name)
    v = {}
    koepfe = {}
    for s in (a.quelle or []):
        if "=" in s:
            n, p = s.split("=", 1)
        else:
            n, p = os.path.splitext(os.path.basename(s))[0], s
        v[n], k = quelle_lesen(p)
        koepfe.update(k)
    if not v:
        v[a.variante], k = quelle_lesen(q)
        koepfe.update(k)
    if a.libc == "alt":         # rebuilt libc of the original programs (userspace/libc_alt), searched before -lc:
        # the program's own archive (all members of its libc part in the original order; `libc_alt.py bau NAME`)
        for i, n in enumerate([name]):
            lp = pfade.ort("userspace", "libc_alt", n, "libc_alt.a")
            if os.path.isfile(lp):
                koepfe["libc_alt%d.a" % i] = open(lp, "rb").read()
        if not koepfe:
            raise SystemExit("no libc_alt archive (python3 -I tools/userspace/libc_alt.py bau init)")
    for hd in list(h) + (a.kopf or []):
        d = pfade.ort(hd) if not os.path.isabs(hd) else hd
        koepfe[os.path.basename(d)] = open(d, "rb").read()
    return v, koepfe


# R33/R39 are exceptions to R5 that c2x's r5pass() has built in (no letter, W10t): not a gap
XCC_EINGEBAUT = ('R33', 'R39')


def xcc_einstellung(name, v):
    """W10s: the `xcc` argument of gast_bauen: the two binaries and the -X letters of the program (c2gegen.c2x_flags = the groups c2x
    implements minus C2_AUS, the same function as `c2gegen lauf --auto`; one letter set for all modules of the program)."""
    import c2gegen
    import xcc
    fl = c2gegen.c2x_flags(name, xcc.REGELN, ("R3",))
    # W10aj: the c2x variant that holds the program's own rule group (ld -> c2xld, cc -> c2xcc, c0 -> c2xc0, else the base c2x);
    # only ONE c2x goes onto the usr disk (4 KB free).  A letter the variant lacks would make c2x abort, so refuse it here already.
    var = c2gegen.c2x_variante(name)
    # W7w (experiment): XCC_C2X_VAR / XCC_EXTRA_LETTERS select another c2x variant and add letters (e.g. c2xas + D for `as`)
    var = os.environ.get("XCC_C2X_VAR", var)
    fl += os.environ.get("XCC_EXTRA_LETTERS", "")
    xcc_pruefe_flags(name, fl, var)     # K1: one check for all group letters (was inline, same message)
    bins = {"xcc": pfade.ort("userspace", "cc", "work", "bau", "xcc_c2_s.bin"),
            "c2x": c2gegen.c2x_bin(var)}
    for b in bins.values():
        if not os.path.isfile(b):
            raise U.Fehlt(b)
    return dict(bins, flags=fl)


# A3: the module of `adb` that holds the one site of R130 (c2x letter b): format.c, function unox
ADB_B_MODULE = ("format.c",)
# W7w: the modules of `as` that hold a site of the c2xas rules (letter D): mkpair (as_misc), yylex (as_lex), cpool (as_dir)
AS_D_MODULE = ("as_misc.c", "as_lex.c", "as_dir.c")


def xcc_pruefe_flags(name, flags, var=None):
    """K1: the host side of `xdeny` for ALL group letters (c2x itself refuses only f h i j y b l V; E P 1 2 M H B K D it ignores silently):
    a letter of a rule group that the c2x variant of the program lacks aborts the build.  `flags` is a string or a {module: string|None} dict."""
    import c2gegen
    var = var or os.environ.get("XCC_C2X_VAR", c2gegen.c2x_variante(name))
    alle = set("".join(c2gegen.GRUPPENBUCHSTABEN.values()))
    erlaubt = set(c2gegen.variante_erlaubt(var))
    for f, fl in (flags.items() if isinstance(flags, dict) else [("*", flags)]):
        fremd = (set(fl or "") & alle) - erlaubt
        if fremd:
            raise SystemExit("%s: flags %s (%s) need another c2x variant than %s" % (name, "".join(sorted(fremd)), f, var))


def xcc_je_modul(name, v, ar, einst):
    """W10y: per-module selection for `bau --xcc`.  A module whose `cc -O -S` text (work/bau/neu_s/<module>.s, plain build) has no site
    of any rule with a c2x letter (host model c2gegen.modell = the program's own rule set) gets flag None = built by plain `cc -O`
    (the shipped c2).  Reason: c2x is 6-7 KB bigger than c2 and as_code (encode, 61K heap with c2) does not fit in the 64 KB segment
    (F5).  Modules with a site keep the program's full letter set (as before W10y).  Single-file programs and missing .s texts: unchanged."""
    import c2gegen
    if name == "c1":       # W6: plain cc -O everywhere; only c12.c has the one BIT site c2x must undo (letter B of c2xc1)
        fl = {"c10.c": "B", "c11.c": None, "c12.c": "B", "c13.c": None}
        xcc_pruefe_flags(name, fl)
        return dict(einst, flags=fl)
    bd = os.path.join(ar, "bau", "neu_s")
    if not os.path.isdir(bd):       # W10ar: sh is built from the variant v7fix (plain cc -O texts in v7fix_s)
        bd = os.path.join(ar, "bau", "v7fix_s")
    files = [f for t in v.values() if isinstance(t, dict) for f in t]       # v = {variant: text | {module.c: text}}
    if not files or not os.path.isdir(bd):
        return einst
    fl = {}
    for f in files:
        if not f.endswith(".c"):
            continue
        q = os.path.join(bd, f[:-2] + ".s")
        if not os.path.isfile(q):
            fl[f] = einst["flags"]
            continue
        _t, cnt = c2gegen.modell(name, open(q, encoding="latin-1").read())
        fl[f] = einst["flags"] if any(k in c2gegen.FLAGBUCHSTABE for k in cnt) else None
        if fl[f] is not None and f[:-2] in c2gegen.SHARE_MODS:
            fl[f] += "S"        # W10z: shared strings above a heap use of XTHR (as_code fits only with them)
    if name == "adb":       # A3: the host model has no R130 (c2_c0_s only), but format.c (unox: `inc SP,#%A ; push`) needs c2xc0 -xb; the other modules stay plain
        for f in ADB_B_MODULE:
            if f in fl:
                fl[f] = einst["flags"]
    if name == "as":        # W7w (13th step): the modules with a rule of c2xas (letter D) go through c2x even without a model site;
        for f in AS_D_MODULE:       # measured on the host: with the as letters and without D the output equals the shipped c2 (byte for byte)
            if f in fl:
                fl[f] = (fl[f] or einst["flags"]) + "D"
    xcc_pruefe_flags(name, fl)      # K1: also the per-module letters (c1: B, adb: b, as: D) against the variant
    return dict(einst, flags=fl)


def xcc_luecken(name, ar):
    """W10s: rules of the host model (c2_emu_s counts on the plain `cc -O -S` text work/bau/neu.s or neu_s/*.s, the program's own C2_AUS)
    that c2x has no letter for; those sites are not reproduced by an xcc build.  {} = the program can be G with xcc (as far as measured)."""
    import c2gegen
    bd = os.path.join(ar, "bau")
    texte = []
    if os.path.isfile(os.path.join(bd, "neu.s")):
        texte = [open(os.path.join(bd, "neu.s"), encoding="latin-1").read()]
    elif os.path.isdir(os.path.join(bd, "neu_s")):
        texte = [open(os.path.join(bd, "neu_s", f), encoding="latin-1").read() for f in sorted(os.listdir(os.path.join(bd, "neu_s")))]
    return xcc_luecken_texte(name, texte)


def xcc_luecken_texte(name, texte):
    """W10u: like xcc_luecken, but on already-read `cc -O -S` texts (one per module); returns {rule: sites} for rules without a c2x letter."""
    import c2gegen
    tot = {}
    for t in texte:
        _s, cnt = U.c2_emu_s(t, c2_aus(name), name == "mkfs", name == "ed", name == "tar", name == "cc", name == "c0")
        for k, n in cnt.items():
            if n and k not in c2gegen.FLAGBUCHSTABE and k not in XCC_EINGEBAUT:
                tot[k] = tot.get(k, 0) + n
        if name == "ld":        # W10v: R97-R100 (c2_ld_s, measured on ld only) now have c2x letters (W10af)
            _s, cnt = U.c2_ld_s(_s)
            for k, n in cnt.items():
                if n and k not in c2gegen.FLAGBUCHSTABE:     # W10af: R97-R100 have letters now
                    tot[k] = tot.get(k, 0) + n
    return tot


def cmd_xccgap(a):
    """W10u: `pipeline.py xccgap [NAME]`: host-only survey of the model rules each program uses that c2x has no letter for (what
    `bau --xcc` would print as the gap), from userspace/NAME/work/bau (neu.s | neu_s/*.s | v7fix_s/*.s).  Prints a table, `ready` = no gap."""
    namen = [a.name] if a.name != "init" else pfade.eintraege("userspace")
    for n in namen:
        bd = pfad(n, "work", "bau")
        texte, art = [], "single"
        for cand in ("neu.s", "neu_s", "v7fix_s"):
            q = os.path.join(bd, cand)
            if os.path.isfile(q):
                texte = [open(q, encoding="latin-1").read()]
            elif os.path.isdir(q):
                texte = [open(os.path.join(q, f), encoding="latin-1").read() for f in sorted(os.listdir(q)) if f.endswith(".s")]
                art = "multi(%d)" % len(texte)
            if texte:
                break
        if not texte:
            continue
        lk = pfad(n, "link.txt")
        if os.path.isfile(lk) and "noopt" in open(lk).read():
            art += ",noopt"
        g = xcc_luecken_texte(n, texte)
        print("%-10s %-14s %s" % (n, art, " ".join("%s(%d)" % (k, g[k]) for k in sorted(g, key=lambda x: int(x[1:]) if x[1:].isdigit() else 0)) or "ready"))


# W10al: programs that were measured BYTE-IDENTICAL with `bau --xcc --libc alt` (reports wk_w10s .. wk_w10ak2); the regression list of
# `xccalle`.  W7w (15th step): `as` is byte-identical too (35798 of 35798) and is in the list.
XCC_GLEICH = ("echo rm wc cat df size chmod chown clri ln mkdir mknod rmdir pwd kill who stty umount mount "
              "init login ls hex pstat mv ncheck nm ar cp date strip od pr ps tar ld cc c0 convert passwd ed cpp c2 cmp dd dcheck icheck mt mkfs sync getty sh c1 as adb").split()   # A5 (plan 59): + adb; W7w15: + as; W10aq: + c2; W10al2: + ed (c2xed); W10am2: + cpp (c2xcpp)
XCC_STICHPROBE = ()       # programs not yet byte-identical (none since W7w step 15)
# W10ar: sh is built from the V7 source variant v7fix (doc/userspace/sh.md): bau --variante v7fix gives work/bau/v7fix.bin, compared with --ist v7fix
XCC_VARIANTE = {"sh": "v7fix"}


def xcc_zeile(name, text, rc):
    """Parse the output of `vergleich` into (name, equal bytes, total bytes, identical).  None counts if the line is missing."""
    m = re.search(r"bytes\s+(\d+) of (\d+) equal", text)
    return (name, int(m.group(1)) if m else None, int(m.group(2)) if m else None, "BYTE-IDENTICAL" in text and rc == 0)


def xcc_tabelle(zeilen):
    """Text table for the rows of xcc_zeile plus a summary line."""
    t = ["program   bytes equal / total   BYTE-IDENTICAL"]
    for n, g, s, ok in zeilen:
        t.append("%-9s %s   %s" % (n, "-- (no result)" if g is None else "%d / %d" % (g, s), "yes" if ok else "no"))
    t.append("identical: %d of %d" % (sum(1 for z in zeilen if z[3]), len(zeilen)))
    return "\n".join(t)


def cmd_xccalle(a):
    """W10al: `pipeline.py xccalle [--nur A,B,..] [--ausgabe FILE]`: rebuild every program of XCC_GLEICH (+ the as sample) with
    `bau --xcc --libc alt`, compare with `vergleich --ist neu_x`, print and write a table.  Each step is a child process, so a
    failing build is recorded and the run goes on (one background run, one timeout around the whole thing)."""
    import subprocess
    namen = a.nur.split(",") if a.nur else list(XCC_GLEICH) + list(XCC_STICHPROBE)
    zeilen = []
    for n in namen:
        base = [sys.executable, "-I", os.path.abspath(__file__)]
        var = XCC_VARIANTE.get(n)
        b = subprocess.run(base + ["bau", n, "--xcc", "--libc", "alt"] + (["--variante", var] if var else []) + (["--host"] if a.host else []),
                           capture_output=True, text=True)
        print("== bau %s rc=%d\n%s" % (n, b.returncode, (b.stdout + b.stderr)[-600:]), flush=True)
        v = subprocess.run(base + ["vergleich", n, "--ist", var or "neu_x"], capture_output=True, text=True)
        z = xcc_zeile(n, v.stdout, v.returncode if b.returncode == 0 else 1)
        zeilen.append(z)
        print("== %s: %s" % (n, z[1:]), flush=True)
    tab = xcc_tabelle(zeilen)
    print(tab)
    if a.ausgabe:
        with open(a.ausgabe, "w") as f:
            f.write(tab + "\n")
    return 0 if all(z[3] for z in zeilen if z[0] not in XCC_STICHPROBE) else 1


def bau_vorbereiten(name, a):
    """-> the job of one program for U.gast_bauen / U.hd_bauen: work folder, variants, headers, libc_alt archives, xcc setting."""
    ar = arbeit_von(name, a)
    v, koepfe = quellen_lesen(name, a)
    xcc_arg = None
    if a.xcc:       # W10s: guest build with xcc + c2x and the program's -X flags, no host rewriting of the .s
        if a.c2emu or a.asm:
            raise SystemExit("--xcc excludes --c2emu and --asm")
        xcc_arg = xcc_je_modul(name, v, ar, xcc_einstellung(name, v))
        if isinstance(xcc_arg["flags"], dict):
            print("xcc per module: plain cc -O for " + (" ".join(f for f, x in xcc_arg["flags"].items() if x is None) or "none"))
        print("xcc build of %s: -X%s; model rules without a c2x letter: %s" % (name, xcc_arg["flags"], xcc_luecken(name, ar) or "none"))
    libs = sorted(k for k in koepfe if k.startswith("libc_alt")) if a.libc == "alt" else []
    return ar, v, koepfe, libs, xcc_arg


# plan 61: programs mutos-plus changed whose plus build is checked in (userspace/NAME/fertig/NAME.bin + NAME.quelle: sha256 of
# the source and headers, then "werkzeug <sha256>" of the guest tool chain): the kernel regression set and the disks take them from here
FERTIG = ("ps", "pstat")


def quellhash(name):
    import hashlib
    _pl, _pf, q, h = info(name)
    d = hashlib.sha256()
    for p in [q] + list(h):
        with open(pfade.ort(p, system="plus"), "rb") as f:
            d.update(os.path.basename(p).encode() + b"\0" + f.read() + b"\0")
    return d.hexdigest()


def fertig_datei(name, endung=".bin"):
    return pfade.ort("userspace", name, "fertig", name + endung, system="plus")


def fertig_lesen(name):
    """-> bytes of the checked-in plus build of NAME; SystemExit when it is missing or older than its sources."""
    p, q = fertig_datei(name), fertig_datei(name, ".quelle")
    if not (os.path.isfile(p) and os.path.isfile(q)) or open(q).read().split("\n")[0] != quellhash(name):
        raise SystemExit("%s: checked-in build missing or stale: MUTOS_SYSTEM=plus pipeline.py bau %s, then pipeline.py fertig %s"
                         % (name, name, name))
    with open(p, "rb") as f:
        return f.read()


def cmd_fertig(name, a):
    """work/bau/VARIANTE.bin (built from the current sources) -> userspace/NAME/fertig/."""
    import erg
    if pfade.system() != "plus" or name not in FERTIG:
        raise SystemExit("fertig: MUTOS_SYSTEM=plus and one of %s" % ", ".join(FERTIG))
    os.makedirs(os.path.dirname(fertig_datei(name)), exist_ok=True)
    shutil.copyfile(os.path.join(arbeit_von(name, a), "bau", a.variante + ".bin"), fertig_datei(name))
    with open(fertig_datei(name, ".quelle"), "w") as f:
        f.write("%s\nwerkzeug %s\n" % (quellhash(name), erg.werkzeug_hash()))
    print("%s: %d B -> %s" % (name, os.path.getsize(fertig_datei(name)), os.path.relpath(fertig_datei(name), U.REPO)))


def cmd_bau(name, a):
    ar, v, koepfe, libs, xcc_arg = bau_vorbereiten(name, a)
    erg = U.gast_bauen(os.path.join(ar, "bau"), v, koepfe, flags=a.flags, asm=a.asm or a.c2emu, parallel=a.parallel, libs=libs, xcc=xcc_arg,
                       hd=a.hd)
    return bau_abschliessen(name, a, ar, v, koepfe, libs, erg)


def cmd_bau_viele(namen, a):
    """--hd with NAME,NAME,...: all programs in one hard disk session (plan 67 H4).  -> {program: {variant: result}}"""
    for was, wert in (("--arbeit", a.arbeit), ("--quelle", a.quelle), ("--kopf", a.kopf), ("--c2emu", a.c2emu)):
        if wert:
            raise SystemExit("%s goes with one program only" % was)
    U.hd_pruefen()
    U.pruefe()
    teile = [(n,) + bau_vorbereiten(n, a) for n in namen]
    auftraege = [dict(name=vn, text=t, kopf=koepfe, flags=a.flags, asm=a.asm, libs=libs, xcc=x)
                 for _n, _ar, v, koepfe, libs, x in teile for vn, t in v.items()]
    ergebnisse = iter(U.hd_bauen(os.path.join(teile[0][1], "bau"), auftraege))
    erg = {}
    for n, ar, v, koepfe, libs, _x in teile:
        print("== %s" % n)
        erg[n] = bau_abschliessen(n, a, ar, v, koepfe, libs, {vn: next(ergebnisse) for vn in v})
    return erg


def bau_abschliessen(name, a, ar, v, koepfe, libs, erg):
    """c2 model round (--c2emu) and writing of binaries, messages and .s into work/bau."""
    os.makedirs(os.path.join(ar, "bau"), exist_ok=True)
    if a.c2emu:     # second round: assemble the rewritten .s (original-c2 model) and link it
        zwei = {}
        for n, r in erg.items():
            if isinstance(r["s"], dict) and r["s"]:        # multi-file: rewrite each module's .s
                zwei[n + "_c2"], tot = {}, {}
                # Modules that are already assembler (.s in link.txt: c1's atof.s and table_z8k.s) are not rewritten and keep
                # their place in the link order; without them the second link round lacks them (Undefined: _regtab ...).
                fixe = {f[:-2] + ".s": t for f, t in v[n].items() if f.endswith(".s")} if isinstance(v.get(n), dict) else {}
                # The second round keeps the module order of quelle_lesen (link.txt if present, else alphabetical -- the same
                # order sorted() gave before); `as` (W7k) has a link.txt without .s modules and lost its order here otherwise.
                reihe = [f[:-2] + ".s" for f in v[n]]
                todo = [(f, fixe[f] if f in fixe else r["s"][f]) for f in reihe if f in fixe or f in r["s"]]
                ohne = {f[:-2] + ".s" for f in getattr(v[n], "noopt", ())}
                for fn, t in todo:
                    if fn in ohne:      # compiled without -O: no c2 to model, the .s is already what cc -S gives
                        zwei[n + "_c2"][fn] = t
                        continue
                    if fn in fixe:
                        zwei[n + "_c2"][fn] = t
                        continue
                    zwei[n + "_c2"][fn], cnt = U.c2_emu_s(t, c2_aus(name), name == "mkfs", name == "ed", name == "tar", name == "cc", name == "c0")
                    if name == "ld":
                        zwei[n + "_c2"][fn], c3 = U.c2_ld_s(zwei[n + "_c2"][fn])
                        cnt.update(c3)
                    if name == "cpp":       # R101-R129, doc/userspace/wk_w2.md
                        zwei[n + "_c2"][fn], c3 = U.c2_cpp_s(zwei[n + "_c2"][fn])
                        cnt.update(c3)
                    for k2, v2 in cnt.items():
                        tot[k2] = tot.get(k2, 0) + v2
                print("%s: c2 model rewrote %s" % (n, tot))
            elif r["s"]:
                zwei[n + "_c2_s"], cnt = U.c2_emu_s(r["s"], c2_aus(name), name == "mkfs", name == "ed", name == "tar", name == "cc", name == "c0")
                if name == "ld":        # R97-R99 on top of the standard model (R45 off), doc/userspace/wk_w13.md
                    zwei[n + "_c2_s"], c3 = U.c2_ld_s(zwei[n + "_c2_s"])
                    cnt.update(c3)
                print("%s: c2 model rewrote %s" % (n, cnt))
        erg2 = U.gast_bauen(os.path.join(ar, "bau"), zwei, koepfe, parallel=a.parallel, libs=libs, hd=a.hd)
        erg.update(erg2)
    for n, r in erg.items():
        if r["bin"]:
            with open(os.path.join(ar, "bau", n + ".bin"), "wb") as f:
                f.write(r["bin"])
        with open(os.path.join(ar, "bau", n + ".err"), "w") as f:
            f.write(r["err"])
        if isinstance(r["s"], dict):
            os.makedirs(os.path.join(ar, "bau", n + "_s"), exist_ok=True)
            for fn, t in r["s"].items():
                with open(os.path.join(ar, "bau", n + "_s", fn), "w") as f:
                    f.write(t)
        elif r["s"]:
            with open(os.path.join(ar, "bau", n + ".s"), "w") as f:
                f.write(r["s"])
        if r["err"].strip():
            print("%s: cc messages:\n%s" % (n, r["err"].strip()))
    return erg


def cmd_vergleich(name, a):
    ar, (ko, raw) = laden(name, a)
    libc = U.libc_archiv(ar)
    soll = U.analysieren(ar, name + "_v", raw, ko, libc, None, log=lambda *x: None,
                       extra=extra_karte(name))   # no hand names: labels must match the built side
    namen = {x[0]: x[2] for x in soll.namen if "|" not in x[2]}
    namen.update(hand_namen(name))
    bd = os.path.join(ar, "bau")
    ist = [a.ist] if a.ist else sorted(f[:-4] for f in os.listdir(bd) if f.endswith(".bin"))
    ergebnis = {}
    for v in ist:
        b = open(os.path.join(bd, v + ".bin"), "rb").read()
        ki, ri = U.roh_von(b)
        ai = U.analysieren(os.path.join(bd, v + "_a"), v, ri, ki, libc, None, log=lambda *x: None,
                           extra=extra_karte(name) if a.karte_extra_beide else ())
        zeilen, z = U.vergleichen(raw, ko, ri, ki, soll.lst, ai.lst, soll.funk, namen,
                                  U.eigen_ende(soll.namen), U.eigen_ende(ai.namen), c2=not a.ohne_c2,
                                  zeiger_soll=soll.zeiger, zeiger_ist=ai.zeiger)
        txt = "\n".join(zeilen) + "\n"
        with open(os.path.join(bd, v + ".bericht"), "w") as f:
            f.write(txt)
        print("== %s\n%s" % (v, txt if a.voll else "\n".join(zeilen[:8])))
        ergebnis[v] = z
    return ergebnis


def check(name):
    """Host-side self test: fetch, map, names; asserts the invariants measured for the program.  0 ok, 77 no emulator."""
    try:
        U.pruefe()
    except U.Fehlt as e:
        print("skipped: %s missing" % e)
        return U.SKIP
    import tempfile
    ar = tempfile.mkdtemp(prefix="uspace_check_")
    platte, pf, _q, _h = info(name)
    k, raw = U.holen(ar, name, platte, pf)
    libc = U.libc_archiv(ar)
    an = U.analysieren(ar, name, raw, k, libc, hand_namen(name), log=lambda *x: None, extra=extra_karte(name))
    fehler = []
    if len(raw) != k[1] + k[2]:
        fehler.append("image length != text+data")
    if "ungueltig 0" not in an.stat or "Ueberlappung 0" not in an.stat:
        fehler.append("map has invalid entries or overlaps:\n" + an.stat)
    starke = {x[2] for x in an.namen if not x[3]}
    for erwartet in ERWARTET.get(name, ()):
        if not any(erwartet in n.split("|") for n in starke):
            fehler.append("libc function %s not found by signature" % erwartet)
    print("%s: text %d data %d, %d functions, %d libc names%s" % (name, k[1], k[2], len(an.funk), len(an.namen),
                                                                   "; OK" if not fehler else ""))
    for f in fehler:
        print("FAIL:", f)
    shutil.rmtree(ar, ignore_errors=True)
    return 1 if fehler else 0


# libc functions that must be found (measured, doc/userspace/init.md)
ERWARTET = {"init": ("signal", "setjmp", "open", "close", "kill", "wait", "alarm", "fork", "execl", "creat", "csv")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["holen", "karte", "bau", "vergleich", "alles", "xccgap", "xccalle", "fertig"])
    ap.add_argument("name", nargs="?", default="init")
    ap.add_argument("--check", nargs="?", const="init", metavar="NAME", help="host-side self test (default init); exit 77 without the emulator")
    ap.add_argument("--arbeit")
    ap.add_argument("--platte")
    ap.add_argument("--pfad")
    ap.add_argument("--ablegen", action="store_true")
    ap.add_argument("--ohne-libc", action="store_true")
    ap.add_argument("--quelle", action="append", help="VARIANTE=DATEI (repeatable)")
    ap.add_argument("--kopf", action="append", help="extra header FILE (put next to the source)")
    ap.add_argument("--flags", default="-O -s")
    ap.add_argument("--asm", action="store_true", help="also cc -S (assembler source of the variant)")
    ap.add_argument("--c2emu", action="store_true", help="also assemble the .s rewritten to the original c2's form (R1-R3)")
    ap.add_argument("--xcc", action="store_true",
                    help="build in the guest with /usr/bin/xcc -O -X<flags of the program> and /usr/lib/c2x instead of cc + host c2 model (W10s; variant name default neu_x; use with --libc alt)")
    ap.add_argument("--libc", choices=["disk", "alt"], default="disk",
                    help="alt = link the rebuilt libc of the original program (userspace/libc_alt/NAME/libc_alt.a) before -lc")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--ist", help="variant to compare")
    ap.add_argument("--karte-extra-beide", action="store_true", help="apply karte_extra.txt (ohne/code lines) to the built image too (same layout only)")
    ap.add_argument("--variante", default="neu", help="name of the default build variant (work/bau/NAME.*); use a speaking name per source state")
    ap.add_argument("--ohne-c2", action="store_true", help="compare without the c2 model (c2_kanon)")
    ap.add_argument("--nur", help="xccalle: comma separated program names instead of the full list")
    ap.add_argument("--ausgabe", help="xccalle: file for the result table")
    ap.add_argument("--voll", action="store_true", help="print the full report")
    ap.add_argument("--hd", action="store_true",
                    help="bau/alles (MUTOS_SYSTEM=plus only): build on the GIDE hard disk in one session; NAME may be a list a,b,c (default: floppies)")
    ap.add_argument("--host", action="store_true",
                    help="build under m8krun on the host instead of in the emulator guest (the default for MUTOS-plus; MUTOS_GASTBAU=1 forces the guest)")
    a = ap.parse_args(argv)
    U.HOST_ERZWUNGEN = a.host
    if a.hd and (a.cmd not in ("bau", "alles") or a.check):
        ap.error("--hd goes with bau and alles only")
    namen = a.name.split(",")
    if len(namen) > 1 and not a.hd:
        ap.error("a list of programs needs --hd")
    if a.xcc and a.variante == "neu":
        a.variante = "neu_x"
    try:
        if a.hd:
            U.hd_pruefen()
        if len(namen) > 1:
            if a.cmd == "alles":
                for n in namen:
                    cmd_holen(n, a)
                    cmd_karte(n, a)
            cmd_bau_viele(namen, a)
            if a.cmd == "bau":
                return 0
            gleich = [all(z["gleich"] for z in cmd_vergleich(n, a).values()) for n in namen]
            return 0 if all(gleich) else 1
        if a.check or a.cmd is None:
            return check(a.check or a.name)
        if a.cmd == "holen":
            cmd_holen(a.name, a)
        elif a.cmd == "karte":
            cmd_karte(a.name, a)
        elif a.cmd == "xccalle":
            return cmd_xccalle(a)
        elif a.cmd == "fertig":
            cmd_fertig(a.name, a)
        elif a.cmd == "xccgap":
            cmd_xccgap(a)
        elif a.cmd == "bau":
            cmd_bau(a.name, a)
        elif a.cmd == "vergleich":
            erg = cmd_vergleich(a.name, a)
            return 0 if all(z["gleich"] for z in erg.values()) else 1
        elif a.cmd == "alles":
            cmd_holen(a.name, a)
            cmd_karte(a.name, a)
            cmd_bau(a.name, a)
            erg = cmd_vergleich(a.name, a)
            return 0 if all(z["gleich"] for z in erg.values()) else 1
    except U.Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return U.SKIP
    return 0


if __name__ == "__main__":
    sys.exit(main())
