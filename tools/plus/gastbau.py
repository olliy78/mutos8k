"""Plan 47 P1.4/P1.5: build the MUTOS kernel entirely in the guest (no host step between source and kernel).

Sources: kernel/plus (assembler, abs.s, bss.s, mk1, mk2, Makefile), kernel/c, kernel/conf, kernel/h, userspace/make.  They go onto
three source disks (the sources do not fit on fewer with the required reserve, doc/plus/gastbau.md 1); the guest builds with
`make -f /mnt/mk1`, the disk is changed (gastlauf.lauf), then the same with mk2 and Makefile; the last one links `lk` and cuts the
kernel file `mutos_1216` with two dd calls.
The host only CHECKS (lk header, end of BSS, kernel file length) and never changes a byte.

bauen, alles and fixpunkt run on the GIDE hard disk by default (plan 67, tools/plus/hdrun.py; --platte says the same): all
sources in /mnt of the root disk, ONE Makefile made of the rules of mk1, mk2 and Makefile, no disk change, the same tools
(vmake, xcc, c2xkopt from the checked-in builds).  The guest runs on --baukernel (default: the checked mutos_1216.plus-p11, not
committed), never on the kernel being built.  --diskette takes the floppy way described above (same bytes, measured): needed
without that kernel or without the CP/M tool chain, for --k1 and for a compiler profile (MUTOS_USR_DISK).
The Python function bauen() is the floppy build, bauen_platte() the one on the hard disk.

bauen --host (plan 72, bauen_host()) builds the same sources with the same makefile and tools on the host under m8krun, in
about 30 s, and applies the same checks; the result is byte by byte that of the guest.  Finished kernels are kept in a store
addressed by the checksum of everything that determines them (tools/plus/kernelablage.py, work/kernelablage).  The tests
build their kernels this way unless MUTOS_GASTBAU=1; fixpunkt builds in the guest and compares with the host build.

  python3 -I tools/plus/gastbau.py bauen --arbeit DIR            build in the guest
                                                                 (hard disk; fixpunkt there: K1, K2 with K1 as build kernel,
                                                                 K1 == K2?, then the work tests on K1)
  python3 -I tools/plus/gastbau.py bauen --arbeit DIR --diskette the same with floppies
  python3 -I tools/plus/gastbau.py bauen --arbeit DIR --host     on the host (--ohne-ablage: build even when the store has it)
  python3 -I tools/plus/gastbau.py ablage [--leeren]             show / empty the store of host-built kernels
  python3 -I tools/plus/gastbau.py boot  --arbeit DIR --kernel F boot F, run the work tests b1..b11
  python3 -I tools/plus/gastbau.py alles --arbeit DIR            build, compare with the host cut, boot
  python3 -I tools/plus/gastbau.py fixpunkt --arbeit DIR         build with the original kernel (K1), then boot K1, build again (K2), K1 == K2?
All commands take --make vmake (default, the V7 make, userspace/ergaenzung/vmake) or --make make (own make, userspace/make).
--ziel em256 (default) builds the kernel of the EM256, --ziel em1024 (plan 61) the one of the EM1024 with mapper: -DEM1024 on every cc
line, module mapinit, abs.s/bss.s made by seg0karte.py.  boot, alles and fixpunkt boot an EM1024 kernel on em1024+mapper; fixpunkt: K1 is
built on --baukernel, K2 on K1 (on em1024+mapper, the boot screen must say so), hard disk only.
  --em BOARD          hard disk: board of the guest that runs --baukernel (em256 default; an EM1024 kernel as build kernel needs
                      em1024+mapper, also to build the EM256 kernel on it)
  --param NAME=VALUE  only --ziel em1024 (plan 61 T7, measurements): other value of a `#define` of the EM1024 branch of param.h
                      (NBUF, NINODE, ...); the tree is not changed.
Exit 77 without the emulator.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import hashlib
import os
import re
import struct
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.dirname(HIER))
import basis  # noqa: E402  (imports gesamtbau, gast_as, gastlauf)
import cpa  # noqa: E402
import emu  # noqa: E402
import seg0karte  # noqa: E402

G = basis.G
gast_as = basis.gast_as
gastlauf = basis.gastlauf
PLUS = pfade.ort("kernel", "plus")
MAPDIR = os.path.join("kernel", "asm")     # plan 61: mapinit.s, linked only into the EM1024 kernel and the probe variants
NICHT_AUF_DISK = ("README.md", "mapinit.s")  # mapinit.s: added by zusatzmodul() when it is linked
CMD_HFE = "a5120_mutos8000_cmd_mfm.hfe"
KENN_ADR = 0x023E                         # identification string of the mutos-plus kernel (kernel/h/m8kc.h M8KID)
FREI_VON, FREI_BIS = 0xE536, 0xEB80      # range of the fixed objects of kernel segment 0 (abs.s, cfree): from BSS_GRENZE up to the table of M8KBOOT (plan 61 M0b)
MAKE = "vmake"     # guest make program on /mnt: "vmake" (V7 make, default, plan 47 P3.4) or "make" (own make)
VMAKE_BIN = pfade.ort("userspace", "ergaenzung", "vmake", "work", "bau", "vmake.bin")
ERG_PY = os.path.join(G.WURZEL, "tools", "userspace", "erg.py")


class Fehler(Exception):
    pass


# Plan 60 R7: deliberately spoiled kernels (effectiveness proof of the regression set).  --var NAME adds -D<switch> to the cc line of
# the module in the in-memory copy of mk1/Makefile (the checked-in files stay as they are); the source change sits under that switch
# in kernel/c (without the switch the code is unchanged).  Switch names differ in their first 8 characters (guest cpp).
# "drop" removes a flag from the line: f8 builds slp.c without -DPLUSCFG = the original wakeup() (fault F8 of plan 54d, no source change).
VARIANTEN = {
    "none": {},                                  # no change: must give the same kernel as without --var
    "f8": {"slp": ("KREGV_F8", ())},      # wakeup() restarts from sp (V7 original) instead of the chain head; slp.c keeps -DPLUSCFG (plan 62 O2 put more under it)
    "nofile": {"fio": ("KREGV_NF", ())},         # ufalloc: NOFILE-1 descriptors
    "pipew": {"pipe": ("KREGV_PW", ())},         # writep: full pipe drops the data instead of sleeping
    "iput": {"iget": ("KREGV_IP", ())},          # iput: inodes with nlink <= 0 keep their table slot
    "kill": {"sys4": ("KREGV_SK", ())},          # kill: no ESRCH
    "ssig": {"sys4": ("KREGV_SS", ())},          # signal: SIGKILL accepted (no EINVAL)
    "bmap": {"subr": ("KREGV_BM", ())},          # bmap: double indirect top level always index 0
    "link": {"sys2": ("KREGV_LK", ())},          # link: i_nlink not incremented
    "umount": {"sys3": ("KREGV_UM", ())},        # umount: busy check skipped
    # Plan 60 R6 (group LAGE): the same kernel with the BSS moved by n bytes (kernel/plus/daten.c, lagepad[4 + KREG_PAD]); no code change
    "pad0": {"daten": ("KREG_PAD=0", ())},
    "pad2": {"daten": ("KREG_PAD=2", ())},
    "pad16": {"daten": ("KREG_PAD=16", ())},
    "pad64": {"daten": ("KREG_PAD=64", ())},
    "pad256": {"daten": ("KREG_PAD=256", ())},
    # plan 61 T3: feasibility probe, kernel text fetched from segment 15 through the mapper (needs an EM1024 with mapper); adds the module of MODULE_DAZU
    "mapprobe": {"main": ("MAPPROBE", ())},
    "mapbad": {"main": ("MAPBAD", ())},          # control of mapprobe: the I entry of text page 3 is valid but points to page 4 of segment 15
    # f8 + padding 132: the original wakeup() is 4 bytes longer; since plan 61 M0b (fdpad gone, BSS of the plus kernel at 8F50) 132 puts the BSS back to the collision position 8FD8H of doc/plus/gastbau.md 17
    # plan 64 U5: KREG_PAD=0.  F8 needs `runout` and the pipe channel of inode entry 46 (inode + 46*74 + 2) in the same sleep hash chain ((x >> 5) & 63);
    # that depends on the shift of the BSS: with the emulator in the kernel (text+data 9720) the original wakeup() (+4 B) puts the BSS at 9724, where both are in
    # chain 57 (measured: la_swap hangs); the old padding 132 (-> 9728+...) left them in different chains and the control stayed green.  `lage_kollision` checks it at every build.
    # plan 65 L4 (BSS +156): with pad 0 the chains are 7/6 (control not built, stage 3 2026-12-19); pad 20 (middle of the window 12..26) -> both 7
    # plan 50 R3 (text+data +982 moves the BSS to 8C9E, F8 +4): the chains agree for pad 22..36 (38/38); 20 no longer does
    # plan 51 P5 (f8lage text+data 8D36 without padding, stage 3 2026-12-22: pad 28 gives 43/42, control stayed green): the chains agree for pad 34..48 (43/43)
    # plan 68 F1 (f8lage text+data 8D52 without padding, measured): pad 38..52 give 44/44, so 40 stays
    "f8lage": {"slp": ("KREGV_F8", ()), "daten": ("KREG_PAD=40", ())},
    # plan 61 T4: the u slots at D400 instead of EC00 (param.h USLBAS; abs.s _uslot follows), so that a forgotten slot access shows
    "uslbas": {"slp": ("KREGV_UB", ()), "text": ("KREGV_UB", ())},
    # control of uslbas: swapin() keeps EC00 (kernel/c/slp.c); must fail under swap load
    "uslbasx": {"slp": ("KREGV_UB -DKREGV_UX", ()), "text": ("KREGV_UB", ())},
}
# plan 61 T8: variants that need another value for a target (--ziel); everything else of VARIANTEN is the same for both kernels.
# f8lage of the EM1024 kernel: the inode table is fixed below the end of the text (6880H), so the pipe channel stays where it is (entry 34
# in the job la: 7256H, chain 18; measured in the WCH column of its pstat -p) and only `runout` moves with the padding.  Plan 68 F1:
# the f8lage kernel without padding has text+data 8F38H (measured), chain 18 for pad 752..783.
# Plan 68 M7c: text+data B406H without padding (computed from the measured B706H), chain 18 for pad 1570..1601.
# Plan 71 C4: +34 B text (computed: B428H), chain 18 for pad 1536..1567.
# Plan 71 C5/C6: text+data BDE6H without padding (host build), runout was in chain 32 with 1552; chain 18 for pad 1090..1120.
# Plan 71 C7: text+data C360H without padding, `runout` moved to offset 1016 of the BSS (f8_runout_spaeter); chain 18 for pad 744..775.
# Plan 69 J1: text+data C76AH without padding (host build), `_file` left bss.s (`runout` now in front of `_cf_a464`); chain 18 for pad 510..541.
# Plan 69 J4: text+data D11AH without padding (host build); chain 18 for pad 78..109.
# Merge of plan 69 and plan 71 C7b: text+data D16EH without padding (host build), pad 10 -> D178H.
# Plan 71 C7b (floor gives way): text+data D25CH without padding, the window D168H..D187H is below; next one (+800H), pad 1820 -> D978H.
VARIANTEN_ZIEL = {
    "em1024": {"f8lage": {"slp": ("KREGV_F8", ()), "daten": ("KREG_PAD=1820", ())}},
}
# inode table entry of the pipe on which the children of the swap load sleep in the job la (the history of the session fixes it)
F8_EINTRAG = {"em256": 46, "em1024": 34}


def variante_schalter(var):
    """-> {module: (switch, flags to drop)} of the variant `var` for the current target."""
    return VARIANTEN_ZIEL.get(ZIEL, {}).get(var) or VARIANTEN.get(var, {})


# these set the slot base of param.h (several modules, the switch is not in their .c files); checked by tests/test_plus_uslot.py
SLOT_VARIANTEN = ("uslbas", "uslbasx")
# variants that link an additional assembler module: name -> (folder, module, replacements in its source); it goes onto the disk of
# mk2 (objs2) and into OBJS
_FUELL = ("\tld\t@r4,#%0000", "\tld\t@r4,#%7FEE")      # probe: "sc #%EE" into the old text instead of zeros (no tables there on em256)
# plan 68 M1: the probes are built from the EM256 sources, which address the process segments directly: (D,0,F) stays physical
# page F and segments 1..15 stay mapped 1:1 (the EM1024 kernel has the u page of process 0 and invalid entries there)
_EINSZUEINS = (("\tld\tr6,r9\n\tadd\tr6,#%0010\n\tsll\tr6,#8\n\tinc\tr6,#3\nmitext:", "mitext:"),
    ("! segments 1..15 stay invalid until mresume !\n", "\tld\tr7,r0\n\tsll\tr7,#4\n\tadd\tr7,r1\n\tsll\tr7,#8\n\tinc\tr7,#3\n\tld\tr6,r7\n"))
# plan 71 C4: the EM1024 kernel has its text in block 1.  The probes (EM256 sources: processes in the segments 1..3) keep it in
# segment 15.
_BLOCK15 = (("\tld\tr6,#%0100\t\t! text: block 1 !\n", "\tld\tr6,#%0F00\n"),
    ("\tadd\tr7,#%0010\t\t! text: page of block 1 !\n", "\tadd\tr7,#%00F0\n"))
MODULE_DAZU = {
    "mapprobe": (MAPDIR, "mapinit", (_FUELL,) + _EINSZUEINS + _BLOCK15),
    "mapbad": (MAPDIR, "mapinit", _EINSZUEINS + _BLOCK15 + (_FUELL, ("\nmiput:\n", "\nmiput:\n\tcp\tr0,#%0000\n\tjr\tne,misto\n\tcp\tr1,#%0003\n\tjr\tne,misto\n\tld\tr7,#%F401\nmisto:\n"))),
}
# Plan 68 M1: controls of the EM1024 kernel that need another line of its MMU module (probe/mapinit.s): {name: ((old, new), ...)}, only with
# --ziel em1024.  seg2offen/winoffen: user mode reaches another segment; invpage: page 7 of the user segment stays invalid (a test setup, the
# kernel must answer EFAULT); ufest: the u page is not switched with the process.
ASM_VARIANTEN = {
    "seg2offen": (("\tdjnz\tr1,mrdata\n", "\tdjnz\tr1,mrdata\n\tld\tr2,#%4200\n\tclr\tr3\n\tld\t@r2,#%0003\n\tld\tr2,#%4100\n"),),
    "winoffen": (("\tld\tr2,#%4300\n\tld\t@r2,#%0000\n\tld\tr2,#%4400\n\tld\t@r2,#%0000\n", ""),),
    "invpage": (("mrdata:\n\tld\tr6,@r4\n", "mrdata:\n\tld\tr6,@r4\n\tcp\tr1,#%0009\n\tjr\tne,mrset\n\tclr\tr6\nmrset:\n"),
                ("mldata:\n\tld\tr6,@r4\n", "mldata:\n\tld\tr6,@r4\n\tcp\tr1,#%0009\n\tjr\tne,mlset\n\tclr\tr6\nmlset:\n")),
    "ufest": (("\tld\tr3,#%F000\n\tld\t@r2,r1\n", "\tld\tr3,#%F000\n"),),
    # plan 68 M4e: the fast path of sc #80H does not write the instruction words of the u page (mresume loads old ones)
    "ovproto": (("ovnew:\n\tld\t@r6,r1\n", "ovnew:\n"), ("ovclr:\n\tld\t@r6,r1\n", "ovclr:\n")),
    # plan 71 C4 (see QUELL_VARIANTEN)
    "hibits": (("\tandb\trl1,#%03\n\tsllb\trl1,#3\n", "\tclrb\trl1\n"),),
    "ovcarry": (("\taddb\trl1,#%08\n", ""),),
    # plan 68 M2, controls of the segment trap: the warning is taken as a violation / the warning is ignored (the stack never grows)
    "warnviol": (("\tjr\tne,stwarn\n\tbit\tr0,#12\n\tjr\tne,stwarn\n", "\tbit\tr0,#12\n"),),
    "nogrow": (("\tld\t%FC56,r1\n", ""),),
}
# Plan 61 T7: controls that need another source line; applied to the copy on the source disk only: {name: (C file, old, new)}
# sigret as before plan 68 M4a: the FCW comes from the user stack, so a program can switch itself to segmented mode
_SIGFCW = ("machdep.c", "u.u_ar0[10] = USERFCW | (u.u_ar0[10] & STEPBIT) | (frame[1] & FCWFLAG);", "u.u_ar0[10] = frame[1];")
# plan 68 M7c: a program with more than 50 KB of data is swapped out in the middle of its exec, after the file is read
# exec() of a program above 225 clicks (none of the tool chain, `as` has 210) swaps the process out once the new size is set
_EXSWAP = ("\t\treadi(ip);\n\t\t/*\n\t\t * set SUID", "\t\treadi(ip);\n\t\tif (ds > 225)\n\t\t\texswp();\n\t\t/*\n\t\t * set SUID",
           "\nexece()\n", """
exswp()
{
	register struct proc *p;
	register a;
	struct user *uwin();

	p = u.u_procp;
	if ((a = malloc(swapmap, swblks(uwin(p->p_addr >> 4)))) == 0)
		return;
	if (savu(u.u_ssav)) {
		sureg(u.u_procp);
		return;
	}
	p = u.u_procp;
	xswap(p, 1, a);
	p->p_flag |= SSWAP;
	qswtch();
}

exece()
""")
# (C file, old, new [, old, new ...])
QUELL_VARIANTEN = {
    # plan 68 M3b, the segment test of tests/test_plus_m1.py (only this way a user program can name another segment); seg2offen and
    # winoffen are its controls and need the same sigret besides their line of the MMU module (ASM_VARIANTEN)
    "sigfcw": _SIGFCW,
    "seg2offen": _SIGFCW,
    "winoffen": _SIGFCW,
    # swap() / physio() send segment n to n & 3, as the EM256 mirrors it: wrong data as soon as a segment >= 4 is used
    "swapseg": ("bio.c", "bp->b_xmem = (coreaddr >> 8) & 0177;", "bp->b_xmem = (coreaddr >> 8) & 3;"),
    "physseg": ("bio.c", "bp->b_xmem = pa >> 16;", "bp->b_xmem = (pa >> 16) & 3;"),
    # plan 68 M2, controls of the pieces (EM1024): raw I/O without SLOCK; without the split at 64 KB; new memory of expand not cleared
    "noslock": ("bio.c", "u.u_procp->p_flag |= SLOCK;\t/* before", ";\t/* before"),
    "nosplit": ("bio.c", "if ((pa & 0xFFFFL) + left > 0x10000L) {", "if (0) {"),
    "swleak": ("bio.c", "mfree(swapmap, t, blkno);", ";"),
    "leak": ("sys1.c", "\t\tmfree(coremap, p->p_ssize, p->p_saddr);", "\t\t;"),
    # plan 68 M3, controls of the shared text (EM1024): every exec loads its own text; the text is mapped writable; the last
    # user of a text does not free its core
    "noshare": ("text.c", "if (xp->x_iptr == ip && (xp->x_flag & XTRC) == 0)", "if (0)"),
    "textrw": ("ureg.c", "v = MAPW((xp->x_caddr >> 4) + i, 1);", "v = MAPW((xp->x_caddr >> 4) + i, 3);"),
    # plan 71 C4, controls of the 4 MB kernel (EM1024): the page bits 8, 9 are dropped in the words C builds (sureg, /dev/mem)
    # / also in the assembler (hibits); the fast path of sc #80H loses the carry from page 255 to 256 (ovcarry)
    # test setup, not a control: with 4 MB coremap gets the last 228 pages only (as many as on the 1 MB card), so the
    # regression set puts the same pressure on memory above page 795
    "hochmem": ("machdep.c", "first = UCLICK0 + PGCL;", "first = memseg > 16 ? 0x31C0 : UCLICK0 + PGCL;"),
    # plan 71 C5, controls of the disk cache (rk.c, EM1024): no new generation at open and close (kcmedia); raw writes do
    # not drop their blocks (kcraw); a failed write is stored (kcwerr); the page bits 8, 9 of the cache pages are lost
    # (kcpage); two units of one drive are two (kcalias)
    "kcmedia": ("rk.c", "#ifndef KREGV_MW\n\t\tkcgone", "#define KREGV_MW\n#ifndef KREGV_MW\n\t\tkcgone"),
    "kcraw": ("rk.c", "#ifndef KREGV_RW\n", "#define KREGV_RW\n#ifndef KREGV_RW\n"),
    "kcwerr": ("rk.c", "#ifndef KREGV_WE\n", "#define KREGV_WE\n#ifndef KREGV_WE\n"),
    "kcpage": ("rk.c", "kcdp = g - (s + 1) * PGCL;", "kcdp = (g - (s + 1) * PGCL) & 0x0FFF;"),
    "kcalias": ("rk.c", "#ifndef KREGV_AL\n", "#define KREGV_AL\n#ifndef KREGV_AL\n"),
    # plan 71 C7, controls of the dynamic cache: the region gives no pages back (kcshrk); a split leaves the old entry
    # (kcsplit); every set is filled whatever the hit rate (kcrule); new memory of a process is not cleared (kcnoclr)
    # C7b: processes take the whole region (kcmin); the shrink that reaches the floor loses one click of memory (kclost);
    # the floor never gives way (kcfirm),
    # holds with swap full (kcswfr), is not lifted by a stuck sched() (kcnolift), both (kcbare)
    "kcmin": ("param.h", "#define\tKCMIN\t28", "#define\tKCMIN\t0"),
    "kclost": ("rk.c", "\tmfree(coremap, kccf.kc_low - c, c);", "\tmfree(coremap, kccf.kc_low - c - (kccf.kc_npage == KCMIN), c);"),
    "kcfirm": ("rk.c", "#ifndef KREGV_SW\n", "#define KREGV_FL\n#define KREGV_SW\n#define KREGV_LF\n#ifndef KREGV_SW\n"),
    "kcswfr": ("rk.c", "#ifndef KREGV_SW\n", "#define KREGV_SW\n#ifndef KREGV_SW\n"),
    "kcnolift": ("rk.c", "#ifndef KREGV_LF\n", "#define KREGV_LF\n#ifndef KREGV_LF\n"),
    "kcbare": ("rk.c", "#ifndef KREGV_SW\n", "#define KREGV_SW\n#define KREGV_LF\n#ifndef KREGV_SW\n"),
    "kcshrk": ("rk.c", "#ifndef KREGV_NS\n\tif (kccf.kc_npage == 0 ||", "#define KREGV_NS\n#ifndef KREGV_NS\n\tif (kccf.kc_npage == 0 ||"),
    "kcsplit": ("rk.c", "#ifndef KREGV_SP\n", "#define KREGV_SP\n#ifndef KREGV_SP\n"),
    "kcrule": ("rk.c", "#ifndef KREGV_NB\n", "#define KREGV_NB\n#ifndef KREGV_NB\n"),
    "kcnoclr": ("slp.c", "\twhile (n--)\n\t\tclearseg(a++);", "\t;"),
    "hisureg": ("param.h", "| (((pg) >> 5) & 030) ", ""),
    "hibits": ("param.h", "| (((pg) >> 5) & 030) ", ""),
    # plan 68 M2b: swfull() counts a process that waits for an inode lock as progress (standstill in exec with memory and swap full)
    "swpinod": ("slp.c", " && rp->p_pri != PINOD) {", ") {"),
    # plan 68 M2c: the growth from a warning waits like a real demand; exece panics without swap blocks for the arguments
    "warnwait": ("trap.c", "xwarn = 1;", "xwarn = 0;"),
    "warnimm": ("slp.c", "nw = w && (p->p_flag & SNWAIT);", "nw = w;"),     # it never waits
    "execpanic": ("sys1.c", "if ((bno = execmap()) == 0) {", "if ((bno = malloc(swapmap, 10)) == 0) {\n\t\tpanic(\"Out of swap\");"),
    "txtswl": ("text.c", "\tif (xp->x_daddr)\n\t\tmfree(swapmap, ctod(xp->x_size), xp->x_daddr);", "\t;"),
    # plan 68 M4b, controls of the overlays (EM1024): sigret does not map the saved overlay; a switch to an absent overlay is
    # accepted; sureg() forgets the mapped overlay (lost on every process switch)
    "ovsig": ("machdep.c", "\t\tu.u_curov = k;\n\t\tovmap();\n", ""),
    "ovnochk": ("text.c", "return(n <= 15 && ovpg(&u, n) != 0);", "return(n <= 15);"),
    "ovfork": ("ureg.c", "k = q->u_curov;", "k = 0;"),
    # plan 68 M4c: the kernel reads and writes the instruction space (ptrace, copyiin) always through overlay 1
    "ovtxc": ("text.c", "k = u.u_curov;\n\tif (all == 0", "k = 1;\n\tif (all == 0"),
    "txtleak": ("text.c", "\t\t\tmfree(coremap, xp->x_size, xp->x_caddr);\n\t\t}\n\t\txdrop(xp);", "\t\t}\n\t\txdrop(xp);"),
    # fault F9: the swap out during exec is forced, once with the correction (exswap) and once without (f9: getxfile() enters u_dsize
    # only after the read)
    "exswap": ("sys1.c",) + _EXSWAP,
    "f9": ("sys1.c", "\t\tu.u_dsize = ds;\n#endif\n\t\tu.u_base = 0;", "#endif\n\t\tu.u_base = 0;") + _EXSWAP,
    # plan 68: controls of the memory management safety net (kregress jobs s1 umem and mm)
    "swshort": ("bio.c", "c = up->u_tsize + up->u_dsize;", "c = up->u_tsize + up->u_dsize - 2;"),      # swap loses the top of the data
    "nozero": ("sys1.c", "\t\t\tclearseg(--a);", "\t\t\t--a;"),                                        # sbreak() does not clear new memory
    "ncargs": ("sys1.c", "if (nc >= NCARGS-1)", "if (nc >= NCARGS-3)"),
    "pokeoff": ("sig.c", "\t\tsuword((caddr_t)ipc.ip_addr, ipc.ip_data);\n\t\tbreak;\n\n\t/* write u */",
                "\t\tbreak;\n\n\t/* write u */"),                                                     # ptrace: poke of data is lost
    "coreu": ("sig.c", "u.u_count = 0x400;", "u.u_count = 0x3F0;"),                                        # core: wrong size of the u area
    "iomodd": ("rdwri.c", "((int)u.u_base&(NBPW-1)) == 0) {", "1) {"),                                      # odd user address copied as words
    # plan 69 J1, controls of job control (EM1024, tests/test_plus_d_jobs.py): wait() reports job stops too; the stopped
    # child of an ending parent is only set running; a traced process is stopped by job control; SIGCONT / SIGKILL do not
    # run a stopped process; SIGSTOP can be caught; the parent gets no SIGCHLD
    "jwait": ("sys1.c", "if ((options & WUNTRACED) && (q->pj_flag & PJWTD) == 0) {", "if ((q->pj_flag & PJWTD) == 0) {"),
    "jorphan": ("sys1.c", "psignal(q, SIGHUP);\n\t\t\t\t\tpsignal(q, SIGCONT);", ";"),
    "jtrace": ("sig.c", "if (p->p_flag&STRC)\n\t\t\treturn(n);\n", ""),
    "jcont": ("sig.c", "(sig == SIGCONT || sig == SIGKIL)", "(sig == SIGKIL)"),
    "jkill": ("sig.c", "(sig == SIGCONT || sig == SIGKIL)", "(sig == SIGCONT)"),
    "jstopc": ("sys4.c", "a < NSIGX && a != SIGSTOP", "a < NSIGX"),
    "jchld": ("sig.c", "\t\tpsignal(pp, SIGCHLD);", "\t\t;"),
    # plan 69 J2: every process of the terminal group gets the stop character; no SIGTTIN; no SIGTTOU
    "jpgrp": ("sys4.c", "if (uap->pgrp)\n\t\tpjof(p)->pj_flag |= PJJOB;", "if (1)\n\t\tpjof(p)->pj_flag |= PJJOB;"),
    "jsusp": ("sig.c", "if (p->p_pgrp == pg && (pjof(p)->pj_flag & PJJOB))", "if (p->p_pgrp == pg)"),
    "jttin": ("sig.c", "\twhile (jbg(tp)) {", "\twhile (0) {"),
    "jttou": ("sig.c", "if (jbg(tp) == 0 || jdeaf(SIGTTOU)", "if (1 || jdeaf(SIGTTOU)"),
    # plan 71 S1: swtch() takes the first process of the best priority as V7 does: the ones at the back starve (kregress fair)
    "lifo": ("slp.c", "if(p->p_pri <= n) {", "if(p->p_pri < n) {"),
    # plan 69 J3: a blocked pending signal ends sleep() early (the callers' loops spin); the mask is not looked at when a
    # signal is taken; a staying handler is reset like a V7 one; sigpause() lets the signal in before it sleeps
    "jsleep": ("slp.c", "if(jpend(rp)) {", "if(rp->p_sig || pjof(rp)->pj_sig) {"),
    "jmask": ("sig.c", "\tn &= ~pjof(p)->pj_mask;\n", ""),
    "jstay": ("sig.c", "if (stay == 0) {", "if (1) {"),
    "jpause": ("sys4.c", "jsetmk(uap->hi, uap->lo);\n\tfor(;;)", "jsetmk(uap->hi, uap->lo);\n\tif (issig())\n\t\tpsig();\n\tfor(;;)"),
}
# the same controls where the line of the target differs
QUELL_ZIEL = {
    "em1024": {"swshort": ("bio.c", "d = up->u_dsize;", "d = up->u_dsize;\n\tif (d > 2)\n\t\td -= 2;"),
               "nozero": ("sys1.c", "\t\t\tclearseg(a++);", "\t\t\ta++;")},
}
VARIANTE = "none"
PARAM = {}         # --param NAME=VALUE (EM1024 only)
BOARD = "em1024+mapper"      # the board of an EM1024 kernel
ZIEL = "em256"     # plan 61 T4: "em256" or "em1024" (seg0karte.ZIELE)
# targets that link an additional assembler module, as in MODULE_DAZU
ZIEL_MODULE = {"em1024": (MAPDIR, "mapinit", ())}


# plan 68 M3: fpemu.s is one source for both kernels and the assembler has no conditionals.  The EM1024 kernel fetches the
# instruction words from the instruction space (copyiin, text.c): the two fetch calls of fpemu go to `geti`, which is added.
FPEMU_EM1024 = (("\tcalr\tgetu\n\tjr\tne,sbus\n\tld\tr11,%48(r13)\n", "\tcalr\tgeti\n\tjr\tne,sbus\n\tld\tr11,%48(r13)\n"),
                # the address word of a memory operand is part of the instruction, too
                ("\tadd\tr0,#4\n\tld\tr1,#2\n\tcalr\tgetu\n", "\tadd\tr0,#4\n\tld\tr1,#2\n\tcalr\tgeti\n"),
                ("\ngetu:\n", "\ngeti:\n\tld\tr2,r13\n\tadd\tr2,#%48\n\tpush\t@r15,r1\n\tpush\t@r15,r2\n\tpush\t@r15,r0\n"
                               "\tcall\t_copyiin\n\tinc\tr15,#6\n\ttest\tr2\n\tret\ngetu:\n"))


def fpemu_ziel(text):
    """the source of fpemu.s for the active target (bytes)"""
    if ZIEL != "em1024":
        return text
    for alt, neu in FPEMU_EM1024:
        if text.count(alt.encode("ascii")) != 1:
            raise Fehler("fpemu.s: %r not found once" % alt)
        text = text.replace(alt.encode("ascii"), neu.encode("ascii"))
    return text


def f8_runout_spaeter(bss_s):
    """The F8 control of the EM1024 kernel: `runout` must share a sleep hash chain with the pipe channel of inode 34.  Since plan 71 C7 the
    reserve above the BSS is too small to get there with the padding alone: move `runout` in bss.s of the control to the place behind the
    block device tables, in front of `_cf_a464` (until plan 69 J1 behind `_file`, which is in abs.s now)."""
    zeile = re.search(rb"(?m)^G\t_runout\tA\[%2 B\]\r?\n", bss_s).group(0)
    rest = bss_s.replace(zeile, b"")
    nach = re.search(rb"(?m)^G\t_cf_a464\tA\[%[0-9A-F]+ B\]\r?\n", rest).group(0)
    return rest.replace(nach, zeile + nach)


def zusatzmodul():
    """the extra module of the active variant or target (as a MODULE_DAZU entry) or None"""
    if VARIANTE in ASM_VARIANTEN:
        if ZIEL != "em1024":
            raise Fehler("--var %s is a variant of the EM1024 kernel (--ziel em1024)" % VARIANTE)
        return (MAPDIR, "mapinit", ASM_VARIANTEN[VARIANTE])
    return MODULE_DAZU.get(VARIANTE) or ZIEL_MODULE.get(ZIEL)


def ziel_anwenden(text):
    """-DEM1024 on every cc line of the text of mk1, mk2 or Makefile (the sizes of param.h must be the same in all modules)."""
    if ZIEL != "em1024":
        return text
    return re.sub(r"(?m)^(\tx?cc .*) -c (\$\(SRC\)/\w+\.c)$", r"\1 -DEM1024 -c \2", text)


def uslot_basis():
    """slot base of the active target and variant"""
    return seg0karte.uslot(ZIEL, [s.split()[0] for s, _ in variante_schalter(VARIANTE).values()])


def param_anwenden(text, werte):
    """param.h with other values in the EM1024 branch of the tunable variables (first `#define NAME` behind `#ifdef EM1024`)."""
    for name, wert in werte.items():
        text, n = re.subn(r"(#ifdef EM1024[^\n]*\n(?:#define[^\n]*\n)*?#define[ \t]+%s[ \t]+)\d+" % re.escape(name),
                          lambda m: m.group(1) + str(wert), text, count=1)
        if n != 1:
            raise Fehler("--param %s: no `#define %s` in an EM1024 block of param.h" % (name, name))
    return text


def modul_dazu(text, dazu):
    """Add the extra assembler module `dazu` (folder, module, replacements; or None) to the text of mk2 (objs2 and its rule) or Makefile (OBJS)."""
    if not dazu:
        return text
    mod = dazu[1]
    if re.search(r"^objs2: ", text, re.M):
        text = re.sub(r"(?m)^(objs2: .*)$", r"\1 %s.o" % mod, text)
        return text.rstrip("\n") + "\n%s.o: $(SRC)/%s.s\n\tas -u -o %s.o $(SRC)/%s.s\n" % (mod, mod, mod, mod)
    return re.sub(r"(?m)^(OBJS = .*?) bss\.o$", r"\1 %s.o bss.o" % mod, text)


def variante_anwenden(text, var):
    """Apply VARIANTEN[var] to the text of mk1 or Makefile (cc lines of the named modules).  -> new text."""
    for mod, (schalter, weg) in variante_schalter(var).items():
        m = re.search(r"^\t(x?cc(?: -X\w*)?) (.*) -c \$\(SRC\)/%s\.c$" % re.escape(mod), text, re.M)
        if not m:
            continue
        cc, flags = m.group(1), m.group(2)
        for w in weg:
            flags = flags.replace(w + " ", "").replace(" " + w, "")
        text = text[:m.start()] + "\t%s %s -D%s -c $(SRC)/%s.c" % (cc, flags, schalter, mod) + text[m.end():]
    return text


def nutzt_xcc():
    """the checked-in makefiles (with the active variant) compile with xcc"""
    return any(re.search(r"^\txcc ", t, re.M) for t in makefiles())


def _usr_datei(pfad, arbeit):
    """a file of the SHIPPED usr disk -> bytes"""
    d = os.path.join(arbeit, "usrdatei")
    os.makedirs(d, exist_ok=True)
    r = subprocess.run([gast_as.disktool(), "get", gast_as.disk(gast_as.PLATTEN["usr.hfe"]), pfad, "--to", d], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    pf = os.path.join(d, pfad)
    if r.returncode or not os.path.exists(pf):
        raise Fehler("disktool get %s: %s" % (pfad, r.stdout.decode("latin-1")))
    return open(pf, "rb").read()


def _cmd_programme(arbeit, namen):
    """Copy programs from the cmd disk (read only) -> {name: bytes}."""
    d = os.path.join(arbeit, "cmdbin")
    os.makedirs(d, exist_ok=True)
    aus = {}
    for n in namen:
        pf = os.path.join(d, "bin", n)
        if os.path.exists(pf):      # disktool does not overwrite; a second build in the same folder
            os.unlink(pf)
        r = subprocess.run([gast_as.disktool(), "get", gast_as.disk(CMD_HFE), "bin/" + n, "--to", d],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode or not os.path.exists(pf):
            raise Fehler("disktool get %s: %s" % (n, r.stdout.decode("latin-1")))
        aus[n] = open(pf, "rb").read()
    return aus


def make_programm():
    """-> {guest name: bytes} for the selected make.  vmake comes from userspace/ergaenzung (the V7 additions, kept only on mutos-plus):
    `erg.py bau vmake` takes the checked-in build fertig/vmake.bin when it is current, else builds it in the guest (~200 s)."""
    if MAKE == "make":
        mk = pfade.ort("userspace", "make")
        return {"make": open(os.path.join(mk, "make.bin"), "rb").read(),
                "make.fileinfo": open(os.path.join(mk, "make.bin.fileinfo"), "r").read()}
    import fcntl
    os.makedirs(os.path.join(G.WURZEL, "work"), exist_ok=True)
    with open(os.path.join(G.WURZEL, "work", ".vmake.lock"), "w") as sperre:     # erg.py rewrites VMAKE_BIN: concurrent builds
        fcntl.flock(sperre, fcntl.LOCK_EX)
        if subprocess.run([sys.executable, "-I", ERG_PY, "bau", "vmake"]).returncode or not os.path.isfile(VMAKE_BIN):
            raise Fehler("erg.py bau vmake failed")
        with open(VMAKE_BIN, "rb") as f:
            return {"vmake": f.read()}


MAKEDATEIEN = ("mk1", "mk2", "Makefile")     # one per source disk, in the order they are built (plan 51 P5: three disks)


def makefiles():
    """-> texts of mk1, mk2, Makefile (with the active variant)"""
    return [modul_dazu(ziel_anwenden(variante_anwenden(open(os.path.join(PLUS, f), "r").read(), VARIANTE)), zusatzmodul()) for f in MAKEDATEIEN]


def quellen(arbeit):
    """-> (disks, cfiles): the source disks (one per MAKEDATEIEN) and per disk the C files on it.  Which C file goes where is read from
    mk1 (objs1: line), mk2 (objs2: line); Makefile (OBJS, links) has the rest.  Every disk carries make and the headers."""
    def lies(pfad, binaer=True):
        return open(pfad, "rb" if binaer else "r").read()
    base = dict(make_programm())
    for h in sorted(os.listdir(G.HQUELLEN)):
        if h.endswith(".h"):
            base[h] = lies(os.path.join(G.HQUELLEN, h))
    if PARAM:
        if ZIEL != "em1024":
            raise Fehler("--param is only for --ziel em1024")
        neu = param_anwenden(base["param.h"].decode("latin-1"), PARAM)
        os.makedirs(arbeit, exist_ok=True)
        seg0karte.PARAM_H = os.path.join(os.path.abspath(arbeit), "param.h")     # abs.s, bss.s and the checks follow
        with open(seg0karte.PARAM_H, "w", encoding="latin-1") as f:
            f.write(neu)
        base["param.h"] = neu.encode("latin-1")
    texte = makefiles()
    cdat = []
    for i, t in enumerate(texte[:-1], 1):
        namen = re.search(r"^objs%d: (.*)$" % i, t, re.M).group(1).replace(".o", "").split()
        cdat.append([c for c in namen if c in G.NAT_CDATEIEN])
    cdat.append([c for c in G.NAT_CDATEIEN if not any(c in d for d in cdat)])
    objs = re.search(r"^OBJS = (.*)$", texte[-1], re.M).group(1).replace(".o", "").split()
    # every C file of kernel/c + kernel/conf exactly once: in the objs list of mk1/mk2 or compiled by a rule of Makefile (and linked)
    for c in G.NAT_CDATEIEN:
        zahl = sum(c in d for d in cdat[:-1]) + len(re.findall(r"^%s\.o:" % re.escape(c), texte[-1], re.M))
        if zahl != 1:
            raise Fehler("C file %s is built %d times (%s)" % (c, zahl, " + ".join(MAKEDATEIEN)))
        if c not in objs:
            raise Fehler("object %s.o is not linked by Makefile" % c)
    disks = []
    for name, text, c in zip(MAKEDATEIEN, texte, cdat):
        d = dict(base)
        d[name] = text
        for x in c:
            d[x + ".c"] = lies(G.cpfad(x))
        disks.append(d)
    if VARIANTE in QUELL_VARIANTEN:
        datei, *paare = QUELL_ZIEL.get(ZIEL, {}).get(VARIANTE) or QUELL_VARIANTEN[VARIANTE]
        for d in [d for d in disks if datei in d]:      # a header is on every source disk
            for alt, neu in zip(paare[::2], paare[1::2]):
                if d[datei].count(alt.encode("ascii")) != 1:
                    raise Fehler("variant %s: %r not found once in %s" % (VARIANTE, alt, datei))
                d[datei] = d[datei].replace(alt.encode("ascii"), neu.encode("ascii"))
    # the other files of kernel/asm go to the disk whose makefile names them; the rest (daten.c, ...) to the last disk
    for n in sorted(os.listdir(PLUS)):
        if n in NICHT_AUF_DISK or n in MAKEDATEIEN:
            continue
        ziel = next((i for i, t in enumerate(texte) if "$(SRC)/%s" % n in t), len(texte) - 1)
        disks[ziel][n] = lies(os.path.join(PLUS, n))
    for d in disks:
        if "fpemu.s" in d:
            d["fpemu.s"] = fpemu_ziel(d["fpemu.s"])
    # abs.s and bss.s of this kernel (the checked-in ones are those of the EM256 without variant)
    schalter = seg0karte.schalter()
    disks[1]["abs.s"] = seg0karte.abs_s_erzeugen(schalter, basis=uslot_basis(), ziel=ZIEL).encode("ascii")
    disks[1]["bss.s"] = seg0karte.bss_s_fuer(schalter, ziel=ZIEL).encode("ascii")
    if ZIEL == "em1024" and VARIANTE == "f8lage":
        disks[1]["bss.s"] = f8_runout_spaeter(disks[1]["bss.s"])
    if zusatzmodul():
        ordner, mod, ersetze = zusatzmodul()
        text = lies(os.path.join(G.WURZEL, "mutos-plus", ordner, mod + ".s"), False)
        for alt, neu in ersetze:
            if text.count(alt) != 1:
                raise Fehler("variant %s: %r not found once in %s.s" % (VARIANTE, alt, mod))
            text = text.replace(alt, neu)
        disks[1][mod + ".s"] = text
    disks[-1].update(_cmd_programme(arbeit, ("dd", "cmp")))
    return disks, cdat


def cfree_lage(abs_s, ureg_c):
    """-> (start, end) of the character blocks, which live outside the BSS (plan 54a K6.1): address from abs.s,
    size NCLIST * 16 from kernel/c/ureg.c.  Raises Fehler when they leave the range E536..EB80."""
    m = re.search(r"^\$ABS %([0-9A-F]{4})\nG\n_cfree\tL$", abs_s, re.M)
    n = re.search(r"^#define\s+NCLIST\s+(\d+)", ureg_c, re.M)
    if not m or not n:
        raise Fehler("_cfree not in abs.s or NCLIST not in ureg.c")
    von = int(m.group(1), 16)
    bis = von + 16 * int(n.group(1))
    if von < FREI_VON or bis > FREI_BIS:
        raise Fehler("cfree %04X..%04X leaves the free range %04X..%04X" % (von, bis, FREI_VON, FREI_BIS))
    return von, bis


def lage_kollision(text_data, bss_s, eintrag=46, inode=None):
    """Plan 64 U5: the sleep hash chains ((x >> 5) & 63, slp.c HASH) of `runout` and of the pipe channel `inode[eintrag] + 2` (struct inode 74 bytes; the entry
    the swap load of the job la uses, doc/plus/gastbau.md 17, F8_EINTRAG) for a kernel whose BSS starts at text_data.  inode: address of the inode table
    when it is not in bss.s (EM1024 kernel: fixed in abs.s).  -> (chain runout, chain pipe)."""
    a, d = text_data, {}
    for n, g in basis.bss_groessen(bss_s):
        d[n] = a
        a += g
    return (d["_runout"] >> 5) & 63, ((d.get("_inode", inode) + eintrag * 74 + 2) >> 5) & 63


def lk_pruefen(lk, bss_s, abs_s, ureg_c):
    """Host check of lk (read only).  -> (text, data, bss, (cfree_start, cfree_end), bss_end); raises Fehler."""
    magic, text, data, bss = struct.unpack(">4H", lk[:8])
    summe = sum(g for _, g in basis.bss_groessen(bss_s))
    bende = text + data + summe       # BSS follows the data
    if bss != summe:
        raise Fehler("lk header bss %d != sum of bss.s (%d)" % (bss, summe))
    if bende > basis.BSS_GRENZE:
        raise Fehler("BSS reaches over cfreelist (%04X): BSS ends %04X" % (basis.BSS_GRENZE, bende))
    slot = seg0karte.abs_symbole(abs_s).get("_uslot")     # plan 61 T4: the slot base of this kernel
    if slot is None:
        raise Fehler("_uslot not in abs.s")
    try:
        if ZIEL == "em1024":        # plan 68 M1: no slots; the window page of uwin() holds neither tables nor data
            seg0karte.fenster_pruefen(text)
        else:
            seg0karte.slots_pruefen(slot, basis.BSS_GRENZE, bende, seg0karte.param("NSLOT", ziel=ZIEL))
        seg0karte.unten_pruefen(abs_s, text, ZIEL)
    except ValueError as e:
        raise Fehler(str(e))
    return text, data, bss, cfree_lage(abs_s, ureg_c), bende


# plan 71: with job control objects and lk (54 KB) no longer fit on drive A together ("ld: output error", 2.5 KB short).  These two
# (27 KB) wait on the root disk (40 KB free) while ld runs
BINDE_AUF_ROOT = ("rk.o", "sys1.o")


def binde_skript(makefile):
    """floppy build, --ziel em1024: the shell script `binde` on the last source disk (a typed line holds only 256 characters).
    Objects, link, kernel file; the objects are emptied after the link (plan 68 M3b: they and the kernel file do not fit; no rm on
    the PATH of this session).  It stops at the first failure, so a cut lk gives no kernel file."""
    objs = re.search(r"(?m)^OBJS = (.*)$", makefile).group(1).split()
    regel = re.search(r"(?m)^mutos_1216: lk\n\t(.*)$", makefile).group(1)
    weg = [o for o in BINDE_AUF_ROOT if o in objs]
    z = ["cd /tmp", "/mnt/%s -f /mnt/%s %s || exit 1" % (MAKE, MAKEDATEIEN[-1], " ".join(objs))]
    z += ["cat %s >/%s || exit 1\ncat /dev/null >%s" % (o, o, o) for o in weg]
    z += ["echo ld -s -o lk", "ld -s -o lk %s || exit 1" % " ".join("/" + o if o in weg else o for o in objs),
          "for i in *.o %s; do cat /dev/null >$i; done" % " ".join("/" + o for o in weg), regel]       # the V7 sh does not redirect ":"
    return "\n".join(z) + "\n"


def bau_befehle():
    befehle = []
    for i, f in enumerate(MAKEDATEIEN):
        if i:
            befehle.append(("wechsel", i))
        bau = "cd /tmp; /mnt/%s -f /mnt/%s" % (MAKE, f)
        if ZIEL == "em1024" and f == MAKEDATEIEN[-1]:
            bau = "sh /mnt/binde"
        befehle.append("(%s) >/tmp/make%d.log 2>&1" % (bau, i + 1))
    return befehle + ["ls -l /tmp >/tmp/ls.log 2>&1"]


def einzel_makefile(texte):
    """texts of mk1, mk2, Makefile -> one makefile for a build without disk change (plan 67): the Makefile followed by the object
    rules of mk1 and mk2; their SRC/CFLAGS lines (equal to those of the Makefile) and their objsN targets are dropped."""
    teile = [texte[-1].rstrip("\n")]
    for name, t in zip(MAKEDATEIEN[:-1], texte[:-1]):
        z, weg = [], False
        for zeile in t.splitlines():
            if re.match(r"(SRC|CFLAGS) = ", zeile):
                if zeile not in texte[-1].splitlines():
                    raise Fehler("%s: '%s' differs from the Makefile" % (name, zeile))
                continue
            if re.match(r"objs\d:", zeile):
                weg = True
                continue
            if weg and zeile.startswith("\t"):
                continue
            weg = False
            if zeile and not zeile.startswith("#"):
                z.append(zeile)
        teile.append("# rules of %s\n%s" % (name, "\n".join(z)))
    return "\n".join(teile) + "\n"


def takte(log):
    """machine cycles at the end of a debugger log"""
    with open(log, errors="replace") as f:
        t = re.findall(r"c-cyc=(\d+)", f.read())
    return int(t[-1]) if t else 0


PLATTE_BEFEHLE = ["(cd /tmp; /mnt/%s -f /mnt/Makefile) >/tmp/make.log 2>&1", "ls -l /tmp >/tmp/ls.log 2>&1"]
PLATTE_RUECK = ("make.log", "ls.log", "lk", "mutos_1216")


def platten_dateien(disks):
    """the files of the three source disks -> ({guest path: content} for hdrun.lauf, the guest paths that get mode 0755)"""
    alles = {}
    for d in disks:
        alles.update(d)
    texte = [alles.pop(n) for n in MAKEDATEIEN]
    dateien = {"mnt/" + n: t for n, t in alles.items() if not n.endswith(".fileinfo")}
    dateien["mnt/Makefile"] = einzel_makefile(texte)
    aus = ["mnt/" + n for n in ("make", "vmake", "dd", "cmp")]
    if nutzt_xcc():
        import kprofil
        kprofil.fertig_pruefen()
        for ziel, quelle in (("usr/bin/xcc", kprofil.XCC_BIN), ("usr/lib/c2x", kprofil.C2K_BIN)):
            with open(quelle, "rb") as f:
                dateien[ziel] = f.read()
            aus.append(ziel)
    return dateien, aus


def bauen_platte(arbeit, baukernel=None, frist=None, em=None):
    """Plan 67 H2: build on the hard disk.  -> as bauen(); a failed guest command raises hdrun.HdRunError."""
    import hdrun
    if os.environ.get("MUTOS_USR_DISK"):
        raise Fehler("--platte takes xcc and c2xkopt from the checked-in builds: MUTOS_USR_DISK (compiler profile) is not supported")
    if emu.fehlt() or cpa.fehlt(werkzeug=True):
        raise gast_as.Fehlt("emulator or CP/M tool chain for the hard disk build (the floppy build needs no CP/M: --diskette)")
    baukernel = os.path.abspath(baukernel or hdrun.BAUKERNEL)
    if not os.path.isfile(baukernel):
        raise Fehler("build kernel %s is missing (not committed): build it with `gastbau.py bauen --diskette` and pass it with "
                     "--baukernel, or build this run with --diskette" % baukernel)
    if baukernel.startswith(os.path.join(os.path.abspath(arbeit), "")):
        raise Fehler("the build kernel %s lies in the work folder: it must not be the kernel being built" % baukernel)
    disks, _ = quellen(arbeit)
    dateien, ausfuehrbar = platten_dateien(disks)
    with open(baukernel, "rb") as f:
        print("build kernel %s sha256 %s" % (baukernel, hashlib.sha256(f.read()).hexdigest()))
    print("hard disk: %d files, %d bytes" % (len(dateien), sum(len(t) for t in dateien.values())))
    aus = {}
    erg = hdrun.lauf(os.path.join(arbeit, "platte"), dateien, [PLATTE_BEFEHLE[0] % MAKE, PLATTE_BEFEHLE[1]], PLATTE_RUECK,
                     kernel=baukernel, ausfuehrbar=ausfuehrbar, programme=False,                           # the build calls none of them
                     frist=frist or hdrun.CAP, ausgabe=aus, em=em)
    print("guest run time (wall clock): %.0f s (+ %.0f s image and boot disk), %d machine cycles = %.0f s, log %s" % (
        aus["dauer"], aus["prep"], aus["takte"], aus["takte"] / hdrun.HZ, aus["log"]))
    for n in ("make.log", "ls.log"):
        print("---", n)
        print((erg.get(n) or b"(missing)").decode("latin-1")[-3000:])
    erg["_dauer"], erg["_takte"] = aus["dauer"], aus["takte"]
    return _ergebnis(arbeit, erg, disks)


def _ergebnis(arbeit, erg, disks):
    """add the sources pruefen() needs and store lk and the kernel in `arbeit`"""
    alles = {}
    for d in disks:
        alles.update(d)
    erg["_bss_s"] = alles["bss.s"]
    erg["_abs_s"] = alles["abs.s"].decode("ascii")
    erg["_ureg_c"] = alles["ureg.c"].decode("latin-1")
    os.makedirs(arbeit, exist_ok=True)
    for n in ("lk", "mutos_1216"):
        if erg.get(n):
            open(os.path.join(arbeit, n), "wb").write(erg[n])
    return erg


def bauen_host(arbeit, parallel=None, ablage=True):
    """Plan 72 H2: build on the host under m8krun (hostbau.py).  -> as bauen(), plus erg["_abgelegt"] (taken from the kernel
    store).  parallel: modules compiled at the same time (default env MUTOS_HOSTBAU_PARALLEL, else 4).  Uses the module
    globals (variant, target, parameters) like bauen(): concurrent builds need a process each."""
    import hostbau
    import m8krun
    if emu.fehlt():
        raise gast_as.Fehlt("emulator project (K1520EMU): the host build needs its Z8000 core and disk tool")
    try:
        m8krun.programm()
    except m8krun.Fehlt as e:          # the emulator is there: a failed compilation is an error, not a skip
        raise Fehler(str(e))
    disks, _ = quellen(arbeit)
    parallel = parallel or int(os.environ.get("MUTOS_HOSTBAU_PARALLEL") or min(4, os.cpu_count() or 1))
    t0 = time.time()
    try:
        e = hostbau.bauen(arbeit, ZIEL, parallel, sources=platten_dateien(disks), ablage=ablage)
    except hostbau.Fehler as x:
        raise Fehler(str(x))
    erg = {"mutos_1216": e["mutos_1216"], "lk": e["lk"], "make.log": e["log"].encode("latin-1"), "_takte": 0,
           "_dauer": time.time() - t0, "_abgelegt": e["abgelegt"]}
    print("host build (m8krun): %.0f s%s%s" % (erg["_dauer"], ", taken from the kernel store" if e["abgelegt"] else "",
                                             ", key %s" % e["schluessel"][:16] if e["schluessel"] else ""))
    return _ergebnis(arbeit, erg, disks)


def hostvergleich(arbeit, gast):
    """compare the guest build `gast` with a fresh host build (without the store) -> list of failures"""
    print("=== host build of the same sources (plan 72)")
    host = bauen_host(arbeit, ablage=False)
    f = ["host build differs from the guest build: %s" % n for n in ("lk", "mutos_1216") if host[n] != (gast.get(n) or b"")]
    print("host build: %s sha256 %s" % ("differs" if f else "byte identical with the guest build,",
                                        hashlib.sha256(host["mutos_1216"]).hexdigest()))
    return f


def weg_argumente():
    """arguments of `gastbau.py bauen` for tests and tools that only need a kernel: the host build, unless MUTOS_GASTBAU=1"""
    return [] if os.environ.get("MUTOS_GASTBAU") == "1" else ["--host"]


def fixpunkt_platte(arbeit, baukernel=None, em=None):
    """K1 built on the hard disk on `baukernel`, K2 built the same way on K1, then the work tests (boot()) on K1;
    -> True when both builds pass pruefen(), K1 == K2 and the work tests show no failure."""
    e1 = bauen_platte(os.path.join(arbeit, "lauf1"), baukernel, em=em)
    f = pruefen(e1)
    for x in f:
        print("FAILURE:", x)
    if f:
        return False
    board = BOARD if ZIEL == "em1024" else em
    e2 = bauen_platte(os.path.join(arbeit, "lauf2"), os.path.join(arbeit, "lauf1", "mutos_1216"), em=board)
    f = pruefen(e2)
    if ZIEL == "em1024" and not laeuft_als_em1024(os.path.join(arbeit, "lauf2", "platte", "lauf.log")):
        f.append("run 2 did not boot K1 as EM1024 kernel (no `mem = ... EM1024` on the screen)")
    for x in f:
        print("FAILURE:", x)
    k1, k2 = e1["mutos_1216"], e2.get("mutos_1216") or b""
    print("K1 sha256 %s (%d B)\nK2 sha256 %s (%d B)" % (hashlib.sha256(k1).hexdigest(), len(k1), hashlib.sha256(k2).hexdigest(), len(k2)))
    ok = not f and gleich(k1, k2)
    for x in hostvergleich(os.path.join(arbeit, "host"), e2):
        print("FAILURE:", x)
        ok = False
    print("=== work tests on K1")
    if ZIEL == "em1024":         # only now: the hard disk builds above refuse MUTOS_USR_DISK, `cc -O` of b9 needs the c2 of mutos-plus
        import basisbau
        basisbau.usr_em1024(arbeit)
    ok = boot(os.path.join(arbeit, "test"), k1) and ok
    print("FIXPUNKT:", "ja" if ok else "NEIN")
    return ok


def laeuft_als_em1024(log):
    """True when the boot screen in the debugger log `log` shows the message of the EM1024 kernel."""
    with open(log, errors="replace") as f:
        return re.search(r"mem = \d+ MUTOS-PLUS \S+ \d EM1024", f.read()) is not None


def gleich(k1, k2):
    """the comparison of the fixpoint"""
    return len(k1) > 0 and k1 == k2


def bauen(arbeit, boot_hfe=None, extra=None, frist=6_000_000_000, dtest=None, rueck_extra=()):
    """Build in the guest.  extra = list of additional shell commands (run after the build; strings or ("wechsel", i)).
    dtest: files of an optional further disk behind the source disks (reached with ("wechsel", len(MAKEDATEIEN))).  rueck_extra: additional names to fetch from /tmp.
    Returns {name: bytes|None} with make1.log make2.log make3.log ls.log lk mutos_1216 and the dict key '_dauer'."""
    disks, cdat = quellen(arbeit)
    # plan 62 O8: the checked-in makefiles compile with xcc + c2xkopt (profile kopt); the usr disk of the guest gets both (a COPY, disks/ stay untouched)
    import kprofil
    usr = kprofil.default_usr(arbeit, [d[f] for f, d in zip(MAKEDATEIEN, disks)])
    if usr:
        print("usr disk with xcc and c2xkopt: %s" % usr)
    if ZIEL == "em1024":
        mk = disks[-1][MAKEDATEIEN[-1]]
        disks[-1]["binde"] = binde_skript(mk.decode("ascii") if isinstance(mk, bytes) else mk)
    for i, d in enumerate(disks, 1):
        print("disk %d: %d files, %d bytes" % (i, len(d), basis.laenge(d)))
    befehle = bau_befehle() + list(extra or [])
    aus = {}
    alle = disks + ([dtest] if dtest else [])
    if dtest:
        print("disk %d: %d files, %d bytes" % (len(alle), len(dtest), basis.laenge(dtest)))
    try:
        erg = gastlauf.lauf(os.path.join(arbeit, "gast"), alle, befehle,
                            ["make1.log", "make2.log", "make3.log", "ls.log", "lk", "mutos_1216"] + list(rueck_extra),
                            boot_hfe=boot_hfe, ausfuehrbar=["make", "vmake", "dd", "cmp", "ps", "pstat", "rm", "cp"], frist=frist, ausgabe=aus)
    finally:
        if usr:                      # the reduced usr disk (one-member libc.a) only serves this session; later boots and tests see the shipped one
            os.environ.pop("MUTOS_USR_DISK", None)
    erg["_takte"] = takte(aus["log"])
    print("guest run time (wall clock): %.0f s, %d machine cycles = %.0f s, log %s" % (
        aus["dauer"], erg["_takte"], erg["_takte"] / 2457600, aus["log"]))
    for n in ("make1.log", "make2.log", "make3.log", "ls.log"):
        print("---", n)
        print((erg.get(n) or b"(missing)").decode("latin-1")[-3000:])
    erg["_dauer"] = aus["dauer"]
    return _ergebnis(arbeit, erg, disks)


def pruefen(erg):
    """Check a build result (host only reads).  Returns the list of failures (empty = ok)."""
    fehler = []
    lk, kern = erg.get("lk"), erg.get("mutos_1216")
    if not lk:
        return ["lk not produced"]
    try:
        text, data, bss, cf, bende = lk_pruefen(lk, erg["_bss_s"], erg["_abs_s"], erg["_ureg_c"])
    except Fehler as e:
        return [str(e)]
    print("lk: text %d data %d bss %d  sha256 %s" % (text, data, bss, hashlib.sha256(lk).hexdigest()))
    if len(lk) < 16 + text + data:
        return ["lk is cut: %d bytes, the header says %d (disk full while linking? see make3.log)" % (len(lk), 16 + text + data)]
    ufenster = seg0karte.param("UWIN", ZIEL) if ZIEL == "em1024" else None
    print("kernel %s: text+data %d = %04X; BSS %04X..%04X (limit %04X); cfree %04X..%04X; %s %04X" % (
        ZIEL, text + data, text + data, text + data, bende, basis.BSS_GRENZE, cf[0], cf[1],
        "u window at" if ufenster else "u slots at", ufenster or seg0karte.abs_symbole(erg["_abs_s"])["_uslot"]))
    u = seg0karte.unten(ZIEL)
    if u:
        print("tables below the end of the text: %04X..%04X, text ends at %04X (%d B free below the window); reserve above the BSS %d B (up to the fixed objects)" % (
            u[0][1], u[-1][1] + u[-1][2], text, ufenster - u[-1][1] - u[-1][2], basis.BSS_GRENZE - bende))
    if not kern:
        return ["mutos_1216 not produced"]
    if len(kern) % 512 or not kern:
        fehler.append("mutos_1216 length %d is not a multiple of 512" % len(kern))
    # what the host would cut from the same lk (comparison only)
    schnitt = lk[16:16 + text + data]
    schnitt = schnitt.ljust((len(schnitt) + 511) // 512 * 512, b"\0")
    print("mutos_1216 (guest): %d bytes sha256 %s; host cut: %d bytes" % (len(kern), hashlib.sha256(kern).hexdigest(), len(schnitt)))
    if kern != schnitt:
        n = next((i for i in range(min(len(kern), len(schnitt))) if kern[i] != schnitt[i]), min(len(kern), len(schnitt)))
        fehler.append("mutos_1216 differs from the host cut of lk (first difference at offset %d)" % n)
    # plan 54c K9.3: identification string at the fixed address
    if kern[KENN_ADR:KENN_ADR + 11] != b"MUTOS-PLUS " or kern[KENN_ADR + 23] != 0:
        fehler.append("no identification string 'MUTOS-PLUS ...' at %04X" % KENN_ADR)
    if VARIANTE == "f8lage":       # the control is only worth something when F8 can strike in this layout
        eintrag = F8_EINTRAG[ZIEL]
        a, b = lage_kollision(text + data, erg["_bss_s"], eintrag, seg0karte.abs_symbole(erg["_abs_s"]).get("_inode"))
        print("f8lage: chain of runout %d, chain of the pipe channel of inode %d: %d" % (a, eintrag, b))
        if a != b:
            fehler.append("control f8lage: runout (chain %d) and the pipe channel (chain %d) do not collide: F8 cannot show" % (a, b))
    # plan 54d: no rule for the start of the BSS any more (the former limits "text + data < 9000H" and "BSS at 8FD8" were the
    # symptom of the wakeup() fault in slp.c, doc/plus/gastbau.md 17); only the end of the BSS is checked (lk_pruefen)
    return fehler


# work tests: gesamtbau.BOOTTEST (b1..b11) plus pstat (P3.1).  pstat reads the kernel tables through /dev/mem.
TESTS = list(G.BOOTTEST) + [
    ("pp", "pstat -p >/tmp/pp 2>&1"),
    ("pi", "pstat -i >/tmp/pi 2>&1"),
    ("pf", "pstat -f >/tmp/pf 2>&1"),
]


def ps_programme():
    """-> {name: bytes} of ps and pstat of mutos-plus (plan 61: one program for both kernels), the checked-in builds."""
    d = os.path.join(os.path.dirname(HIER), "userspace")
    if d not in sys.path:
        sys.path.append(d)
    import pipeline
    return {n: pipeline.fertig_lesen(n) for n in ("ps", "pstat")}


def testdateien(arbeit):
    """Files the work tests need in the current directory (/mnt): t.c, t2.c, prf.c, the kernel headers, ps, pstat (the last two the checked-in mutos-plus builds)."""
    q = {"t.c": "int f(a)\nint a;\n{\n\treturn a + 1;\n}\n",
         "t2.c": "main()\n{\n\tint i, s;\n\ts = 0;\n\tfor (i = 1; i <= 100; i++)\n\t\ts += i;\n"
                 "\tprintf(\"summe = %d\\n\", s);\n}\n",
         "prf.c": open(G.cpfad("prf"), "rb").read()}
    for h in sorted(os.listdir(G.HQUELLEN)):        # prf.c includes param.h, systm.h, buf.h
        if h.endswith(".h"):
            q[h] = open(os.path.join(G.HQUELLEN, h), "rb").read()
    q.update(ps_programme())
    return q


def _zeilen(text):
    return [z for z in text.replace("\r", "").split("\n") if z.strip()]


def bewerten(name, text):
    """Automatic judgement of one work test output (str).  -> list of failures (empty = ok)."""
    f = []
    if text is None:
        return ["%s: no output file" % name]
    if re.search(r"not found|\bcore\b|cannot|can't|No space|error", text, re.I):
        f.append("%s: error text in the output" % name)
    z = _zeilen(text)
    if name != "b4" and not z:         # b4 = `cc -c t.c`: silent on success
        f.append("%s: empty output" % name)
    if name == "b1" and not re.search(r"\.profile", text):
        f.append("b1: no .profile in ls -l /")
    elif name == "b2" and not re.search(r"^init$", text, re.M):
        f.append("b2: no init in ls /etc")
    elif name in ("b3", "b7") and not re.search(r"return a \+ 1", text):
        f.append("%s: cat of t.c missing" % name)
    elif name == "b4" and z:
        f.append("b4: cc -c t.c printed something")
    elif name == "b5" and not re.search(r"\bt\.o\b", text):
        f.append("b5: no t.o")
    elif name == "b7" and not re.search(r"\b35\b.*/tmp/e1", text):
        f.append("b7: e1 is not 35 bytes")
    elif name == "b8" and len(re.findall(r"summe = 5050", text)) != 2:
        f.append("b8: summe = 5050 not exactly twice")
    elif name == "b9" and not re.search(r"\b1600\b.*\bprf\.o\b", text):
        f.append("b9: no prf.o with 1600 bytes")
    elif name == "b10":
        if not any(re.search(r"\bsh\b", l) for l in z):
            f.append("b10: no sh line in ps")
        if not any(re.search(r"\bps\b", l) for l in z):
            f.append("b10: no ps line in ps")
    elif name == "b11" and not re.search(r"/dev/lp", text):
        f.append("b11: no /dev/lp in ls -l")
    elif name == "pp":
        n = sum(1 for l in z if PSTAT_P_BELEGT.search(l))
        if n < 3:
            f.append("pp: pstat -p lists %d occupied entries (< 3)" % n)
    return f


# pstat -p line of an occupied process-table entry: `LOC S F ...` with LOC = 4 hex digits (measured 2026-11-16, doc/plus/gastbau.md 5)
PSTAT_P_BELEGT = re.compile(r"^[0-9A-F]{4}\s+\d")


def boot(arbeit, kernel_bytes, frist=20_000_000_000):
    """Boot the kernel, run the work tests (TESTS) in the guest, judge them (bewerten).  -> True when no failure."""
    if ZIEL == "em1024":                                            # plan 61: over CP/A on the board with the mapper
        import cpa_lauf
        return cpa_lauf.boot(arbeit, kernel_bytes, frist=frist, em=BOARD)
    lade = G.ladediskette(arbeit, kernel_bytes)
    aus = {}
    erg = gast_as.gast_befehle(os.path.join(arbeit, "boot"), testdateien(arbeit), [b for _, b in TESTS], [n for n, _ in TESTS],
                               frist=frist, ausgabe=aus, boot_hfe=lade, schirm=True, ausfuehrbar=["ps", "pstat"])
    print("boot test run time (wall clock): %.0f s, log %s" % (aus["dauer"], aus["log"]))
    return auswerten(erg)


def auswerten(erg, tests=None):
    """Print and judge the test outputs in erg (tests: those that ran, default TESTS).  -> True when no failure."""
    fehler = []
    for n, b in tests or TESTS:
        v = erg.get(n)
        print("--- %s  (%s)" % (b, "missing" if v is None else "ok"))
        t = None if v is None else v.decode("latin-1")
        if t is not None:
            print(t.rstrip())
        fehler += bewerten(n, t)
    for x in fehler:
        print("FAILURE:", x)
    print("bewerten: %s" % ("no failure" if not fehler else "%d failure(s)" % len(fehler)))
    return not fehler


def fixpunkt(arbeit, k1_datei=None):
    """P3.2: run 1 builds K1 with the original kernel; run 2 boots K1, builds K2 and compares K2 with K1 in the guest and on the host.
    No source disk has room for K1 and the test files, so a further disk behind them carries k1, cmp, the test files and the headers;
    the work tests run on it (cwd /mnt).
    k1_datei: use that file as K1 instead of run 1 (only to repeat run 2 with the same K1; the test and the plan do the full fixpunkt).
    -> True when cmp.log is empty, gleich exists, K1 == K2 and bewerten finds no failure."""
    os.makedirs(arbeit, exist_ok=True)
    if k1_datei:
        k1 = open(k1_datei, "rb").read()
        print("=== run 1 skipped: K1 = %s (%d B, sha256 %s)" % (k1_datei, len(k1), hashlib.sha256(k1).hexdigest()))
    else:
        print("=== run 1: build with the original kernel")
        e1 = bauen(os.path.join(arbeit, "lauf1"))
        f = pruefen(e1)
        for x in f:
            print("FAILURE:", x)
        if f:
            return False
        k1 = e1["mutos_1216"]
    lade = G.ladediskette(os.path.join(arbeit, "lade_k1"), k1)
    print("=== run 2: boot K1, build, cmp with K1, work tests")
    dt = testdateien(arbeit)
    dt["k1"] = k1
    dt.update(_cmd_programme(arbeit, ("cmp", "rm", "cp")))      # rm and cp: not on the PATH of the session, the programs ride on the test disk
    libc_zurueck = []
    if nutzt_xcc():
        # plan 62 O8: the build session's usr disk carries xcc + c2xkopt and a one-member libc.a (usr has 4 KB free); the work tests (b8 links with
        # printf) need the shipped libc.a: it rides on the test disk and replaces the small one after the build (xcc and c2x go, they are not needed any more)
        dt["libc.a"] = _usr_datei("lib/libc.a", arbeit)
        libc_zurueck = ["/mnt/rm -f /usr/bin/xcc /usr/lib/c2x /usr/lib/libc.a", "/mnt/cp /mnt/libc.a /usr/lib/libc.a"]
    extra = [("wechsel", len(MAKEDATEIEN)),
             "cmp /tmp/mutos_1216 /mnt/k1 >/tmp/cmp.log 2>&1 && ls -l /tmp/mutos_1216 >/tmp/gleich 2>&1",
             "/mnt/rm -f /tmp/*.o"] + libc_zurueck + [b for _, b in TESTS]
    e2 = bauen(os.path.join(arbeit, "lauf2"), boot_hfe=lade, extra=extra, dtest=dt, rueck_extra=["cmp.log", "gleich"] + [n for n, _ in TESTS])
    ok = not pruefen(e2)
    k2 = e2.get("mutos_1216")
    cmplog, gleich = e2.get("cmp.log"), e2.get("gleich")
    print("cmp.log: %s; gleich: %s" % ("missing" if cmplog is None else "%d bytes" % len(cmplog), "missing" if gleich is None else gleich.decode("latin-1").strip()))
    if cmplog:
        print(cmplog.decode("latin-1"))
        ok = False
    if gleich is None:
        ok = False
    if k2 is None:
        print("FAILURE: K2 not produced")
        return False
    print("K1 sha256 %s (%d B)\nK2 sha256 %s (%d B)" % (hashlib.sha256(k1).hexdigest(), len(k1), hashlib.sha256(k2).hexdigest(), len(k2)))
    if k1 != k2:
        ok = False
        m = [i for i in range(min(len(k1), len(k2))) if k1[i] != k2[i]]
        print("FAILURE: K1 != K2: %d differing bytes (length %d/%d); first offsets: %s" % (
            len(m) + abs(len(k1) - len(k2)), len(k1), len(k2), " ".join("%04X" % i for i in m[:20])))
    for x in hostvergleich(os.path.join(arbeit, "host"), e2):
        print("FAILURE:", x)
        ok = False
    if not auswerten(e2):
        ok = False
    print("FIXPUNKT:", "ja" if ok else "NEIN")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("bauen", "boot", "alles", "fixpunkt", "ablage"))
    ap.add_argument("--arbeit")
    ap.add_argument("--kernel")
    ap.add_argument("--make", choices=("vmake", "make"), default="vmake", help="guest make program (default vmake, the V7 make)")
    ap.add_argument("--var", choices=sorted(set(VARIANTEN) | set(QUELL_VARIANTEN) | set(ASM_VARIANTEN)), default="none", help="plan 60 R7: build a deliberately spoiled kernel (see VARIANTEN)")
    weg = ap.add_mutually_exclusive_group()
    weg.add_argument("--platte", action="store_true", help="bauen/alles/fixpunkt on the GIDE hard disk (the default)")
    weg.add_argument("--diskette", action="store_true", help="bauen/alles/fixpunkt with floppies")
    weg.add_argument("--host", action="store_true", help="bauen/alles on the host under m8krun (plan 72)")
    ap.add_argument("--ohne-ablage", action="store_true", help="--host: do not use the kernel store")
    ap.add_argument("--leeren", action="store_true", help="ablage: remove every entry")
    ap.add_argument("--ziel", choices=seg0karte.ZIELE, default="em256", help="plan 61: kernel for the EM256 (default) or the EM1024 with mapper")
    ap.add_argument("--baukernel", help="hard disk only: the kernel the build runs on (default mutos-plus/disks/gebaut/mutos_1216.plus-p11)")
    ap.add_argument("--em", choices=("em256", "em1024", "em1024+mapper"), help="hard disk only: board of the guest that runs --baukernel")
    ap.add_argument("--param", action="append", default=[], metavar="NAME=VALUE", help="--ziel em1024: other value in param.h")
    ap.add_argument("--k1", help="fixpunkt --diskette: use this file as K1 instead of building it (repeat run 2 only)")
    a = ap.parse_args(argv)
    if a.cmd == "ablage":
        import kernelablage
        if a.leeren:
            print("%d entries removed" % kernelablage.leeren())
        e = kernelablage.eintraege()
        print("%s: %d kernels, %.1f MB" % (kernelablage.ordner(), len(e), sum(g for _, g, _ in e) / 1e6))
        return 0
    if not a.arbeit:
        ap.error("--arbeit is required")
    if a.host and a.cmd not in ("bauen", "alles"):
        ap.error("--host is for bauen and alles")
    if a.ohne_ablage and not a.host:
        ap.error("--ohne-ablage needs --host")
    global MAKE, VARIANTE, ZIEL
    MAKE = a.make
    VARIANTE = a.var
    ZIEL = a.ziel
    PARAM.clear()
    for p in a.param:
        name, _, wert = p.partition("=")
        if not wert.isdigit() or ZIEL != "em1024":
            ap.error("--param NAME=VALUE with a number, only with --ziel em1024")
        PARAM[name] = int(wert)
    if ZIEL != "em256" and a.cmd == "fixpunkt" and a.diskette:
        ap.error("--ziel %s fixpunkt: only on the hard disk" % ZIEL)
    if ZIEL != "em256" and VARIANTE in MODULE_DAZU:
        ap.error("--var %s already links mapinit: not with --ziel %s" % (VARIANTE, ZIEL))
    a.platte = not a.diskette and not a.host
    if a.baukernel and not a.platte:
        ap.error("--baukernel is for the hard disk build, not with --diskette")
    if a.em and not a.platte:
        ap.error("--em is for the hard disk build, not with --diskette")
    if a.k1 and a.platte:
        ap.error("--k1 needs --diskette (on the hard disk: --baukernel)")
    import hdrun
    try:
        gast_as.pruefe_hilfsmittel()
        if a.cmd == "boot":
            return 0 if boot(a.arbeit, open(a.kernel, "rb").read()) else 1
        if a.cmd == "fixpunkt":
            ok = fixpunkt_platte(a.arbeit, a.baukernel, a.em) if a.platte else fixpunkt(a.arbeit, a.k1)
            return 0 if ok else 1
        if a.host:
            erg = bauen_host(a.arbeit, ablage=not a.ohne_ablage)
        else:
            erg = bauen_platte(a.arbeit, a.baukernel, em=a.em) if a.platte else bauen(a.arbeit)
        f = pruefen(erg)
        for x in f:
            print("FAILURE:", x)
        if f:
            return 1
        if a.cmd == "alles" and not boot(a.arbeit, erg["mutos_1216"]):
            print("FAILURE: boot/work tests")
            return 1
        return 0
    except gast_as.Fehlt as e:
        print("skip: missing", e)
        return 77
    except (hdrun.HdRunError, Fehler) as e:
        print("FAILURE:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
