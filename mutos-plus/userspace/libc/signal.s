! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
! MUTOS-plus (plan 71 A1): the frame is made by csv/cret, not by push r14, so that longjmp() finds r8..r13, see setjmp.s. !
! MUTOS-plus (plan 71 E3b): tables of 23 entries for the signals up to 22 (job control of the EM1024 kernel, plan 69;
  shipped: 20); 1..15 behave as before, a kernel without job control rejects the numbers above 16. !
signal_ module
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
X	cerror	PR;
G	_signal	PR
E
_signal:
	call	csv
	ldm	r0,%0004(r14),#2
	ld	r4,#%0016
	cp	r0,#%0017
	jp	ge,cerror
	ld	r3,r0
	sla	r3,#1
	ld	r2,dvect(r3)
	ld	dvect(r3),r1
	rr	r1,#1
	rl	r1,#1
	jr	ule,$1
	lda	r1,tvect(r3)
$1:
	sc	#%30
	jp	ult,cerror
	bit	r4,#0
	jr	eq,$2
	ld	r2,r4
$2:
	jp	cret
tvect:
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
asyncex:
	sub	r15,#%001E
	ldm	@r15,r0,#15
	ld	r7,%001E(r15)
	sub	r7,#tvect+%2
	ld	r2,dvect(r7)
	srl	r7,#1
	push	@r15,r7
	call	@r2
	inc	r15,#2
	ldm	r0,@r15,#15
	add	r15,#%0020
	sc	#%00
end _signal
$SECTION BSS_B
I
dvect:
$REL	$+%2E
$SDEFAULT
end signal_
