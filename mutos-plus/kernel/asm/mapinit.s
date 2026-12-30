mapinit module
$NONSEGMENTED
constant
	FP	:= r14
	SP	:= r15
	X	:= external
	G	:= global
	I	:= internal
	A	:= array
	PR	:= procedure
	E	:= entry
	B	:= byte
	W	:= word
	BV	:= bval
	WV	:= wval
	LV	:= lval
	L	:= label
! Plan 61: linked into the EM1024 kernel only (gastbau.py --ziel em1024); first call of main().  Copies the kernel text to !
! physical block 1 (plan 71 C4; before MAPEN that is logical segment 1), fills mapper context 0, switches MAPEN and PROTEN on and then CLEARS the old text in segment 0 (0400h..etext): the !
! tables below the end of the text (buffers, buffer headers, inodes; abs.s) start as zero like the BSS.  Nothing may use them !
! before.  Every start does all of this, a warm start too (the mapper keeps its contents over a reset).  Stops with a message !
! without an EM1024 with mapper.  The probe variants mapprobe/mapbad of gastbau.py fill a trap pattern instead of zeros. !
! Context 0 (plan 68 M1): instruction entries of segment 0 = text pages in block 1, pages 10h.. (V); data entries 0..E of !
! segment 0 = segment 0 1:1 (V W); data entry F = u page of process 0 (the page of block 1 behind the text, param.h UCLICK0; !
! the build checks that text and this page fit into 64 KB), V W; ALL OTHER entries invalid.  Segment 1 !
! is loaded by mresume (the running process), segments 3 and 4 are copy windows of mcopyseg, mclrseg and memwin, page D !
! of segment 0 (data) is the window of uwin.  Needs a SEGSEL that maps the data cycles of the system too (plan 68 M0); !
! mapinit stops with a message when it does not. !
! Table window: segment 64+s, offset page*1000h, +800h = instruction entry; word = page number, protection (V 1, W 2). !
! Mapper register: SOUT, bits 0..3 context, 10h MAPEN, 40h PROTEN; the assembler has no SOUT, so it is given as WV %3B07;port. !
! Code run while the CPU is in segmented mode uses register pairs and relative jumps only. !
G
_mresume	L
G
_mcopyse	L
G
_mclrseg	L
G
_uwin	L
G
_memwin	L
G
_mload	L
G
_mfind	L
G
_segtrap	L
G
_ovfast	L
G	_mapinit	PR
E
_mapinit:
	dec	r15,#14
	ldm	@r15,r8,#7
	ld	r0,%EBA8
	cp	r0,#%0010
	jr	ne,mifail
! mc_nseg = 16 does not tell about the mapper.  Without it segment 64 is a mirror of segment 0: write the complement of word 0 !
! (reserved word of the reset entry) to segment 64 and see whether segment 0 changed, before the table is written. !
	ld	r4,#%0000
	ld	r5,#%0000
	ld	r6,#%4000
	ld	r7,#%0000
	ldctl	r10,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r0,@r4
	ld	r1,r0
	com	r1
	ld	@r6,r1
	ld	r2,@r4
	ld	@r4,r0
	ldctl	fcw,r10
	cp	r2,r0
	jr	eq,miok
mifail:
	call	_mchinit
	push	@r15,#mimsg
	call	_printf
	inc	r15,#2
mihang:
	halt
	jr	mihang
miok:
	clr	r0
	WV	%3B07;WV %0000
! r8 = text length (even), r9 = pages, r10 = old FCW, r11 = words of the pages !
	ld	r8,#_etext
	ld	r9,r8
	add	r9,#%0FFF
	srl	r9,#12
	ld	r11,r9
	sll	r11,#11
	ld	r12,r8
	srl	r12,#1
! plan 68 M2: the segment trap gets its own entry (PSA entry 20h, PC word at 26h).  The address of trapent found there goes !
! into the jp of _segtrap (trapent is local to low.s); both before the text is copied !
! and before the switch to segmented mode (there a direct address is a segmented one) !
	ld	r0,%0026
	ld	stjump+2,r0
	ld	r0,#_segtrap
	ld	%0026,r0
! plan 68 M4e: the system call trap (PSA entry 18h, PC word at 1Eh) goes to _ovfast, which passes everything else on to !
! trapent through the same jp !
	ld	r0,#_ovfast
	ld	%001E,r0
	ldctl	r10,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
! copy the text to block 1; the rest of the last page there gets the trap pattern, nothing may be fetched from there !
	ld	r4,#%0000
	ld	r5,#%0000
	ld	r6,#%0100		! text: block 1 !
	ld	r7,#%0000
	ld	r2,r12
	ldir	@r6,@r4,r2
	ld	r2,r11
	sub	r2,r12
	jr	eq,mitab
mifill:
	ld	@r6,#%7FEE
	inc	r7,#2
	djnz	r2,mifill
! all 512 entries of context 0: r0 = segment, r1 = page, rr2 = window address, r6 = D entry, r7 = I entry !
mitab:
	ld	r2,#%4000
	clr	r0
miseg:
	clr	r1
mipage:
	clr	r6
	clr	r7
	cp	r0,#%000F
	jr	eq,miput
	cp	r0,#%0000
	jr	ne,miuser
	ld	r6,r1
	sll	r6,#8
	inc	r6,#3
	cp	r1,#%000F
	jr	ne,mitext
! (D,0,F): u page of process 0, page 10h + r9 !
	ld	r6,r9
	add	r6,#%0010
	sll	r6,#8
	inc	r6,#3
mitext:
	cp	r1,r9
	jr	uge,miput
	ld	r7,r1
	add	r7,#%0010		! text: page of block 1 !
	sll	r7,#8
	inc	r7,#1
	jr	miput
miuser:
! segments 1..15 stay invalid until mresume !
miput:
	ld	r3,r1
	sll	r3,#12
	ld	@r2,r6
	add	r3,#%0800
	ld	@r2,r7
	inc	r1,#1
	cp	r1,#%0010
	jr	ne,mipage
	add	r2,#%0100
	inc	r0,#1
	cp	r0,#%0010
	jr	ne,miseg
! the stack of this start moves to the u page of process 0 (behind the text in block 1): copy page F, nothing is pushed from here !
! to the end of MAPEN !
	ld	r4,#%0000
	ld	r5,#%F000
	ld	r6,#%0100		! stack: block 1, page r9 !
	ld	r7,r9
	sll	r7,#12
	ld	r2,#%0800
	ldir	@r6,@r4,r2
! MAPEN and PROTEN: the next instruction already comes from block 1 !
	ld	r0,#%0050
	WV	%3B07;WV %0000
! does SEGSEL map the data cycles of the system?  Segment 3 = page D of segment 0: a write there must show at 0D000H !
	ld	r2,#%4300
	ld	r3,#%0000
	ld	@r2,#%0D03
	ld	r4,#%0000
	ld	r5,#%D000
	ld	r0,@r4
	ld	r1,r0
	com	r1
	ld	r6,#%0300
	ld	r7,#%0000
	ld	@r6,r1
	ld	r6,@r4
	ld	@r4,r0
	ld	@r2,#%0000
	ldctl	fcw,r10
	cp	r6,r1
	jr	eq,miseg1
	call	_mchinit
	push	@r15,#mimsg2
	call	_printf
	inc	r15,#2
mihang2:
	halt
	jr	mihang2
miseg1:
! clear the old text 0400h..etext in segment 0 (data space: not mapped or mapped 1:1) !
	ld	r4,#%0400
	ld	@r4,#%0000
	ld	r5,#%0402
	ld	r2,r12
	sub	r2,#%0201
	ldir	@r5,@r4,r2
_mapdone:
	ldm	r8,@r15,#7
	inc	r15,#14
	ret
mimsg:
	BV %45;BV %4D;BV %31;BV %30;BV %32;BV %34;BV %20;BV %6B
	BV %65;BV %72;BV %6E;BV %65;BV %6C;BV %3A;BV %20;BV %6E
	BV %6F;BV %20;BV %45;BV %4D;BV %31;BV %30;BV %32;BV %34
	BV %20;BV %77;BV %69;BV %74;BV %68;BV %20;BV %6D;BV %61
	BV %70;BV %70;BV %65;BV %72;BV %2C;BV %20;BV %68;BV %61
	BV %6C;BV %74;BV %0A;BV %00
mimsg2:
	BV %45;BV %4D;BV %31;BV %30;BV %32;BV %34;BV %20;BV %6B
	BV %65;BV %72;BV %6E;BV %65;BV %6C;BV %3A;BV %20;BV %53
	BV %45;BV %47;BV %53;BV %45;BV %4C;BV %20;BV %64;BV %6F
	BV %65;BV %73;BV %20;BV %6E;BV %6F;BV %74;BV %20;BV %6D
	BV %61;BV %70;BV %20;BV %73;BV %79;BV %73;BV %74;BV %65
	BV %6D;BV %20;BV %64;BV %61;BV %74;BV %61;BV %2C;BV %20
	BV %68;BV %61;BV %6C;BV %74;BV %0A;BV %00
end _mapinit
! ------------------------------------------------------------------------------------------------------------------ !
! plan 68 M1/M2.  All routines write the table window with FCW %C000 (segmented, interrupts off) and register pairs. !
! mresume(addr, save): resume() of low.s.  addr = core address of the u page of the new process, save = label in its u.  First !
! the data entry (0, F) is switched to that page: from that instruction on the stack is the one of the new process, no stack !
! access until the registers of the save area are loaded.  Then segment 1 is loaded from the mapper words the u page holds !
! at F000 (16 for data, 16 for instruction fetches; sureg() in ureg.c). !
G	_mresume	PR
E
_mresume:
	call	_spl7
	inc	r15,#2
	popl	rr8,@r15
	ld	r1,r8
	call	pgword
	inc	r1,#3
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4000
	ld	r3,#%F000
	ld	@r2,r1
	clr	r4
	ld	r5,#%F000
	ld	r2,#%4100
	clr	r3
	ld	r1,#%0010
mrdata:
	ld	r6,@r4
	ld	@r2,r6
	inc	r5,#2
	add	r3,#%1000
	djnz	r1,mrdata
	ld	r3,#%0800
	ld	r1,#%0010
mrtext:
	ld	r6,@r4
	ld	@r2,r6
	inc	r5,#2
	add	r3,#%1000
	djnz	r1,mrtext
	ldctl	fcw,r0
	ldm	r7,@r9,#9
	call	_spl0
	ldk	r2,#1
	jp	@r7
end _mresume
! mload(): segment 1 from the mapper words of the current u page (sureg) !
G	_mload	PR
E
_mload:
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	clr	r4
	ld	r5,#%F000
	ld	r2,#%4100
	clr	r3
	ld	r1,#%0010
mldata:
	ld	r6,@r4
	ld	@r2,r6
	inc	r5,#2
	add	r3,#%1000
	djnz	r1,mldata
	ld	r3,#%0800
	ld	r1,#%0010
mltext:
	ld	r6,@r4
	ld	@r2,r6
	inc	r5,#2
	add	r3,#%1000
	djnz	r1,mltext
	ldctl	fcw,r0
	ret
! plan 71 C4: r1 = click (256 bytes; bits 0..3 do not matter) -> the mapper word of its page without protection bits: page !
! bits 0..7 in the frame byte, bits 8 and 9 in bits 3 and 4 of the protection byte (param.h MAPW).  The only place in !
! assembler that puts a page into such a word.  Changes r1 and flags only.  Nonsegmented mode only (call). !
pgword:
	rl	r1,#2
	rl	r1,#2
	andb	rl1,#%03
	sllb	rl1,#3
	ret
end _mload
! ------------------------------------------------------------------------------------------------------------------ !
! plan 68 M2: segment trap.  SIN from any port reads the fault word: low byte segment and A15..A12, bit 9 read, bit 11 !
! valid, bit 12 writable, bit 13 warning of the entry.  Violation (not valid, or write without W): the access is suppressed, !
! and trapent makes SIGSEG (user) or takes the fault exit (copyin, fubyte ..).  Warning (the lowest stack page): the access !
! is done; u.u_segw (0FC56h) notes the page.  From user mode trap() grows the stack at once, from system mode (copyout on !
! the stack) the instruction just goes on and trap() grows at the end of the system call.  trapent takes the kind of the !
! trap from the flags: FCW 4024h as in the PSA. !
G	_segtrap	PR
E
_segtrap:
	pushl	@r15,rr0
	WV	%3B05;WV %0000
	bit	r0,#11
	jr	eq,stviol
	bit	r0,#9
	jr	ne,stwarn
	bit	r0,#12
	jr	ne,stwarn
stviol:
	bit	%0006(r15),#14
	jr	ne,stgo
	clr	%FC56
	jr	stgo
stwarn:
	ld	r1,r0
	and	r1,#%000F
	add	r1,#%0010
	ld	%FC56,r1
	bit	%0006(r15),#14
	jr	eq,stgo
	popl	rr0,@r15
	iret
stgo:
	ld	r0,#%4024
	ldctl	fcw,r0
	popl	rr0,@r15
stjump:
	jp	stjump
end _segtrap
! ------------------------------------------------------------------------------------------------------------------ !
! plan 68 M4e: fast path of sc #80H (switch the overlay; r0 = 0..15, returns the old number in r0, nothing else changes). !
! Entered for EVERY system call, interrupts off (PSA FCW 4018h), stack: identifier, FCW, PC segment, PC.  Taken only for !
! identifier 7F80h from normal mode without single step, a program with overlays and a present overlay (or 0); all the !
! rest (and the refusals) goes on to trapent with the flags of the PSA entry, from which trapent takes the trap type. !
! The table behind the mapper words of the u page (ovtab, ureg.c): F040h+2k = first page << 8 | pages of overlay k, !
! F060h = address of the instruction word behind the root, F062h = mapper offset of that entry, 0 = no overlays. !
! Only the instruction entries root .. root + max(old, new) - 1 change: written into the mapper and into the u page !
! (mresume loads them from there).  No runrun/signal check: a pending interrupt is taken in normal mode behind iret. !
G	_ovfast	PR
E
_ovfast:
	WV	%0DF1;WV	%7F80		! cp @r15,#%7F80 !
	jr	ne,ovnot
	dec	r15,#14
	ldm	@r15,r1,#7
	ld	r1,%0010(r15)
	and	r1,#%4800
	jr	ne,ovrest
	test	%F062
	jr	eq,ovrest
	cp	r0,#%000F
	jr	ugt,ovrest
	ld	r1,r0
	add	r1,r1
	ld	r2,%F040(r1)
	test	r2
	jr	ne,ovhave
	test	r0
	jr	ne,ovrest
ovhave:
	ldb	rl1,%FC15		! u_curov !
	clrb	rh1
	ld	r3,r1
	add	r3,r3
	ld	r3,%F040(r3)
	ld	r4,r2
	and	r4,#%000F		! r4 = pages of the new overlay !
	ld	r5,r3
	and	r5,#%000F
	sub	r5,r4			! r5 = pages of the old one behind them !
	jr	ge,ovcnt
	clr	r5
ovcnt:
	ldb	%FC15,rl0
	ld	r0,r1			! the result: the old number !
	ld	r1,r2
	call	pgword
	incb	rl1,#1			! r1 = mapper word of the first new page: valid, read only !
	ld	r7,%F060
	ld	r3,%F062
	ld	r2,#%C000
	ldctl	fcw,r2
! segmented: rr2 = mapper window of segment 1, rr6 = the word in the u page, rr14 = stack !
	ld	r2,#%4100
	clr	r6
	test	r4
	jr	eq,ovzero
ovnew:
	ld	@r6,r1
	ld	@r2,r1
	inc	r7,#2
	add	r3,#%1000
	addb	rh1,#1			! the next page; the carry into the page bits 8, 9 !
	jr	uge,ovnc
	addb	rl1,#%08
ovnc:
	djnz	r4,ovnew
ovzero:
	test	r5
	jr	eq,ovdone
	clr	r1
ovclr:
	ld	@r6,r1
	ld	@r2,r1
	inc	r7,#2
	add	r3,#%1000
	djnz	r5,ovclr
ovdone:
	ldm	r1,@r14,#7
	inc	r15,#14
	iret
ovrest:
	ldm	r1,@r15,#7
	inc	r15,#14
ovnot:
	WV	%8DE3			! resflg c,z,s !
	WV	%8D11			! setflg v: with d (untouched) the flags of 4018h !
	jr	stjump
end _ovfast
! mcopyseg(src, dst): 256 bytes from click src to click dst (physical), through the windows segment 3 and 4 !
G	_mcopyse	PR
E
_mcopyse:
	ld	r4,%0002(r15)
	ld	r6,%0004(r15)
	ld	r1,r4
	call	pgword
	inc	r1,#3
	ld	r5,r1
	ld	r1,r6
	call	pgword
	inc	r1,#3
	ld	r7,r1
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4300
	clr	r3
	ld	@r2,r5
	ld	r2,#%4400
	ld	@r2,r7
	ld	r5,r4
	and	r5,#%000F
	sll	r5,#8
	ld	r4,#%0300
	ld	r7,r6
	and	r7,#%000F
	sll	r7,#8
	ld	r6,#%0400
	ld	r2,#%0080
	ldir	@r6,@r4,r2
! the windows are closed again: nothing but the running process is mapped for user mode !
	ld	r2,#%4300
	ld	@r2,#%0000
	ld	r2,#%4400
	ld	@r2,#%0000
	ldctl	fcw,r0
	ret
end _mcopyse
! mclrseg(click): zero 256 bytes (physical), through the window segment 4 !
G	_mclrseg	PR
E
_mclrseg:
	ld	r6,%0002(r15)
	ld	r1,r6
	call	pgword
	inc	r1,#3
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4400
	clr	r3
	ld	@r2,r1
	ld	r7,r6
	and	r7,#%000F
	sll	r7,#8
	ld	r6,#%0400
	ldl	rr4,rr6
	inc	r7,#2
	ld	r2,#%007F
	ld	@r4,#0
	ldir	@r6,@r4,r2
	ld	r2,#%4400
	ld	@r2,#%0000
	ldctl	fcw,r0
	ret
end _mclrseg
! uwin(pg): page D of segment 0 shows the u page in physical page pg; returns the address of the u area in it (%DC00) !
G	_uwin	PR
E
_uwin:
	ld	r1,%0002(r15)
	sll	r1,#4
	call	pgword
	inc	r1,#3
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4000
	ld	r3,#%D000
	ld	@r2,r1
	ldctl	fcw,r0
	ld	r2,#%DC00
	ret
end _uwin
! mpeek(click, off): the word at byte off (even) of the 256 bytes at click (physical), through the window segment 3 !
G	_mpeek	PR
E
_mpeek:
	ld	r4,%0002(r15)
	ld	r5,%0004(r15)
	ld	r1,r4
	call	pgword
	inc	r1,#3
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4300
	clr	r3
	ld	@r2,r1
	and	r4,#%000F
	sll	r4,#8
	add	r5,r4
	ld	r4,#%0300
	ld	r6,@r4
	ld	@r2,#%0000
	ldctl	fcw,r0
	ld	r2,r6
	ret
end _mpeek
! mpoke(click, off, word): store there (ptrace writes into a shared text) !
G	_mpoke	PR
E
_mpoke:
	ld	r4,%0002(r15)
	ld	r5,%0004(r15)
	ld	r6,%0006(r15)
	ld	r1,r4
	call	pgword
	inc	r1,#3
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4300
	clr	r3
	ld	@r2,r1
	and	r4,#%000F
	sll	r4,#8
	add	r5,r4
	ld	r4,#%0300
	ld	@r4,r6
	ld	@r2,#%0000
	ldctl	fcw,r0
	ret
end _mpoke
! mfind(click, off, a, b, d): 8 words at byte off (even) of the 256 bytes at click (physical), through the window segment 3: !
! the first i (0..7) where word i is a and the word d bytes behind it is b, -1: none (disk cache, rk.c) !
G	_mfind	PR
E
_mfind:
	ld	r4,%0002(r15)
	ld	r5,%0004(r15)
	ld	r6,%0006(r15)
	ld	r7,%0008(r15)
	ld	r1,r4
	call	pgword
	inc	r1,#3
	and	r4,#%000F
	sll	r4,#8
	add	r5,r4
	ld	r4,%000A(r15)
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4300
	clr	r3
	ld	@r2,r1
	ld	r2,#%0300
	ld	r3,r5
	ld	r1,#8
mfloop:
	cp	r6,@r2
	jr	ne,mfnext
	add	r3,r4
	cp	r7,@r2
	jr	eq,mfhit
	sub	r3,r4
mfnext:
	inc	r3,#2
	djnz	r1,mfloop
	ld	r1,#%FFFF
	jr	mfend
mfhit:
	neg	r1
	add	r1,#8
mfend:
	ld	r2,#%4300
	clr	r3
	ld	@r2,#%0000
	ldctl	fcw,r0
	ld	r2,r1
	ret
end _mfind
! memwin(entry): data entry of page 0 of segment 3 (0 = closed), the window of /dev/mem !
G	_memwin	PR
E
_memwin:
	ld	r1,%0002(r15)
	ldctl	r0,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
	ld	r2,#%4300
	clr	r3
	ld	@r2,r1
	ldctl	fcw,r0
	ret
end _memwin
end mapinit
