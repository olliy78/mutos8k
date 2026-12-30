! MUTOS-plus (plan 69 J1): signal() for the signal numbers up to 22 (job control of the EM1024 kernel).  Copy of
  userspace/libc/signal.s with tables of 23 entries (shipped: 20); link it in front of -lc.  J3 puts it into libc.a. !
jsignal_ module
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
end jsignal_
