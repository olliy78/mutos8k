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
! Plan 61 T3/T4: linked into the EM1024 kernel (gastbau.py --ziel em1024) and the probe (--var mapprobe); called by main() before startup().  Copies the kernel !
! text to segment 15, fills mapper context 0, switches MAPEN and PROTEN on and then overwrites the old text in segment 0 with a trap !
! pattern.  Table window: segment 64+s, offset page*1000h, +800h = instruction entry; word = page number, protection (V 1, W 2). !
! Mapper register: SOUT, bits 0..3 context, 10h MAPEN, 40h PROTEN; the assembler has no SOUT, so it is given as WV %3B07;port. !
! Code run while the CPU is in segmented mode uses register pairs and relative jumps only. !
G	_mapinit	PR
E
_mapinit:
	dec	r15,#14
	ldm	@r15,r8,#7
	ld	r0,%EBA8
	cp	r0,#%0010
	jr	eq,miok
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
	ldctl	r10,fcw
	ld	r3,#%C000
	ldctl	fcw,r3
! copy the text; the rest of the last page in segment 15 gets the trap pattern, nothing may be fetched from there !
	ld	r4,#%0000
	ld	r5,#%0000
	ld	r6,#%0F00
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
	cp	r1,r9
	jr	uge,miput
	ld	r7,r1
	add	r7,#%00F0
	sll	r7,#8
	inc	r7,#1
	jr	miput
miuser:
	ld	r7,r0
	sll	r7,#4
	add	r7,r1
	sll	r7,#8
	inc	r7,#3
	ld	r6,r7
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
! MAPEN and PROTEN: the next instruction already comes from segment 15 !
	ld	r0,#%0050
	WV	%3B07;WV %0000
	ldctl	fcw,r10
! overwrite the old text 0400h..etext in segment 0 (data space, never mapped) with "sc #%EE" !
	ld	r4,#%0400
	ld	@r4,#%7FEE
	ld	r5,#%0402
	ld	r2,r12
	sub	r2,#%0201
	ldir	@r5,@r4,r2
_mapdone:
	ldm	r8,@r15,#7
	inc	r15,#14
	ret
mimsg:
	BV %6D;BV %61;BV %70;BV %70;BV %72;BV %6F;BV %62;BV %65
	BV %3A;BV %20;BV %6E;BV %6F;BV %20;BV %45;BV %4D;BV %31
	BV %30;BV %32;BV %34;BV %20;BV %6D;BV %61;BV %70;BV %70
	BV %65;BV %72;BV %2C;BV %20;BV %68;BV %61;BV %6C;BV %74
	BV %0A;BV %00
end _mapinit
end mapinit
