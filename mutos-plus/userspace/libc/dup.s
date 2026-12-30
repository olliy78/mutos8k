! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
! MUTOS-plus (plan 71 A1): the frame is made by csv/cret, not by push r14, so that longjmp() finds r8..r13, see setjmp.s. !
dup_ module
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
G	_dup	L
G	_dup2	PR
E
_dup2:
	ld	r3,#%0040
	jr	$1
_dup:
	xor	r3,r3
$1:
	call	csv
	ldm	r0,%0004(r14),#2
	or	r0,r3
	sc	#%29
	jp	ult,cerror
	ld	r2,r4
	jp	cret
end _dup2
end dup_
