! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
! MUTOS-plus (plan 71 A1). jmp_buf = r14, r15 (at entry of setjmp) and return address. longjmp() takes SP, r14 and the !
! return address from the jmp_buf in every case; V7/MUTOS let cret take down the frame found under the setjmp caller, so SP !
! moved by the argument count of that callee. r8..r13 come from the first frame of the chain whose saved r14 is that of !
! the setjmp caller: a frame made by csv. All libc assembler routines that can be interrupted by a signal therefore use !
! csv/cret (they do not change r8..r13, so their frame holds the registers of their caller). ovl.s does the same. !
setjmp_ module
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
X	csv	PR;
X	cret	PR;
G	_setjmp	PR
E
_setjmp:
	ld	r1,%0002(r15)
	inc	r1,#6
	push	@r1,@r15
	push	@r1,r15
	push	@r1,r14
	xor	r2,r2
	ret
end _setjmp
G	_longjmp	PR
E
_longjmp:
	call	csv
	ldm	r1,%0004(r14),#2
	test	r2
	jr	ne,$1
	ldk	r2,#1
$1:
	ld	r0,@r14
	cp	r0,@r1
	jr	eq,$2
	ld	r14,r0
	test	r0
	jr	ne,$1
	jr	$3
$2:
	ldm	r8,%FFF4(r14),#6
$3:
	ld	r3,%0004(r1)
	ld	r4,%0002(r1)
	ld	r14,@r1
	ld	r15,r4
	inc	r15,#2
	jp	@r3
end _longjmp
end setjmp_
