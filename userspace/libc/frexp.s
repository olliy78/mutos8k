! RECONSTRUCTED (W8b): instruction text from the disassembly of the shipped libc.a member (z8kdis), labels and declaration order from its symbol table (the first mention of a name fixes its place in the table); the EPA (float) instructions stand as data words (WV), the as has no mnemonic for EXT4F/EXT0F !
frexp_ module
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
G	_frexp	PR
E
_frexp:
	call	csv
	ld	r0,%0004(r14)
	ld	r6,r0
	res	r0,#15
	srl	r0,#4
	test	r0
	jr	eq,small
	and	r6,#%800F
	or	r6,#%3FE0
	ld	%0004(r14),r6
	sub	r0,#%03FE
rue:
	ld	r1,%000C(r14)
	ld	@r1,r0
	WV	%4FE4
	WV	%8003
	WV	%4
	jp	cret
small:
	ld	r0,#%FC01
	ldl	rr2,%0004(r14)
	ldl	rr4,%0008(r14)
	testl	rr2
	jr	ne,$2
	testl	rr4
	jr	eq,$3
$2:
	or	r6,#%7FFF
$1:
	addl	rr4,rr4
	adc	r3,r3
	adc	r2,r2
	dec	r0,#1
	bit	r2,#4
	jr	eq,$1
	res	r2,#4
	or	r2,#%03FE
	or	r2,r6
	ldl	%0004(r14),rr2
	ldl	%0008(r14),rr4
	jr	rue
$3:
	xor	r0,r0
	jr	rue
end _frexp
end frexp_
