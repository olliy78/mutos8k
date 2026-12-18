# Makefile of the MUTOS kernel (plan 47).  Plan 62 O8: every C module is compiled by `xcc -X<letters> -O` = the c2 variant c2xkopt with the size rules
# (Q A2/A3, R A5/A6, C A4, L B1, N B2, U A8; the hot modules clock trap bio slp tty tty2 without C: +6 cycles per return, doc/plus/kopt.md 4.4);
# xcc and c2xkopt come from userspace/{cc,c2}/fertig on a copy of the usr disk (tools/plus/kprofil.py).  Profile `o` (plain cc -O): kprofil.py bauen --profil o..  Call in the guest:  cd /tmp; /mnt/vmake -f /mnt/Makefile  (V7 make; the own make works too)
# Sources and headers are on /mnt (drive D), objects and result on /tmp (drive A).
# Default target mutos_1216: the kernel file = lk without the 16-byte header, padded to a multiple of 512 bytes.
# Two dd calls in a pipe (an intermediate file does not fit on drive A, measured 2026-11-16: no space left).
SRC = /mnt
CFLAGS = -O -I$(SRC)
OBJS = low.o shim.o abs.o alloc.o bio.o clock.o dev0.o fio.o iget.o lp.o machdep.o main.o malloc.o nami.o pipe.o prf.o rdwri.o rk.o sig.o slp.o subr.o sys1.o sys2.o sys3.o sys4.o text.o trap.o tty.o tty2.o ureg.o conf.o sysent.o fpemu.o daten.o bss.o

mutos_1216: lk
	/mnt/dd if=lk ibs=16 skip=1 obs=512 | /mnt/dd of=mutos_1216 bs=512 conv=sync
lk: $(OBJS)
	ld -s -o lk $(OBJS)
low.o: $(SRC)/low.s
	as -u -o low.o $(SRC)/low.s
shim.o: $(SRC)/shim.s
	as -u -o shim.o $(SRC)/shim.s
fpemu.o: $(SRC)/fpemu.s
	as -u -o fpemu.o $(SRC)/fpemu.s
bss.o: $(SRC)/bss.s
	as -u -o bss.o $(SRC)/bss.s
abs.o: $(SRC)/abs.s
	as -u -o abs.o $(SRC)/abs.s
slp.o: $(SRC)/slp.c $(SRC)/param.h
	xcc -XQRLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/slp.c
subr.o: $(SRC)/subr.c $(SRC)/param.h
	xcc -XQRCLNU -O -I$(SRC) -c $(SRC)/subr.c
sys1.o: $(SRC)/sys1.c $(SRC)/param.h
	xcc -XQRCLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/sys1.c
sys2.o: $(SRC)/sys2.c $(SRC)/param.h
	xcc -XQRCLNU -O -I$(SRC) -c $(SRC)/sys2.c
sys4.o: $(SRC)/sys4.c $(SRC)/param.h
	xcc -XQRCLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/sys4.c
text.o: $(SRC)/text.c $(SRC)/param.h
	xcc -XQRCLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/text.c
trap.o: $(SRC)/trap.c $(SRC)/param.h
	xcc -XQRLNU -O -DPLUSCFG -Dbackup=sigret -I$(SRC) -c $(SRC)/trap.c
tty.o: $(SRC)/tty.c $(SRC)/param.h
	xcc -XQRLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/tty.c
tty2.o: $(SRC)/tty2.c $(SRC)/param.h
	xcc -XQRLNU -O -I$(SRC) -c $(SRC)/tty2.c
ureg.o: $(SRC)/ureg.c $(SRC)/param.h
	xcc -XQRCLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/ureg.c
conf.o: $(SRC)/conf.c $(SRC)/param.h
	xcc -XQRCLNU -O -DPLUSCFG -Dcf_a620=ipc -Dcf_a628=buffers -Dcf_ceac=rfdbuf -I$(SRC) -c $(SRC)/conf.c
sysent.o: $(SRC)/sysent.c $(SRC)/param.h
	xcc -XQRCLNU -O -I$(SRC) -c $(SRC)/sysent.c
daten.o: $(SRC)/daten.c $(SRC)/param.h $(SRC)/proc.h
	xcc -XQRCLNU -O -DPLUSCFG -I$(SRC) -c $(SRC)/daten.c
