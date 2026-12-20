! RECONSTRUCTED (W8b): instruction text from the disassembly of the shipped libc.a member (z8kdis), labels and declaration order from its symbol table (the first mention of a name fixes its place in the table); the EPA (float) instructions stand as data words (WV), the as has no mnemonic for EXT4F/EXT0F !
fltpr_ module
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
X	_gcvt	PR;
X	_fcvt	PR;
X	_ecvt	PR;
G	pfloat	L
G	pscien	L
G	sign	L
G	decpt	L
G	pgen	PR
E
pgen:
	push	@r15,r10
	push	@r15,r11
	test	r11
	jr	ne,$1
	ld	@r15,#%0006
$1:
	WV	%FD4
	WV	%8003
	inc	r13,#8
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_gcvt
	inc	r15,#12
$2:
	testb	@r10
	ret	eq
	inc	r10,#1
	jr	$2
pfloat:
	push	@r15,#sign
	push	@r15,#decpt
	test	r9
	jr	ne,$4
	ldk	r11,#6
$4:
	push	@r15,r11
	WV	%FD4
	WV	%8003
	inc	r13,#8
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_fcvt
	inc	r15,#14
	test	sign
	jr	eq,$5
	ldb	@r10,#%2D
	inc	r10,#1
$5:
	ld	r1,decpt
	ld	r4,r1
	test	r4
	jr	gt,$6
	ldb	@r10,#%30
	inc	r10,#1
$6:
	test	r4
	jr	le,$7
$8:
	ldb	rh3,@r2
	ldb	@r10,rh3
	inc	r2,#1
	inc	r10,#1
	djnz	r1,$8
$7:
	test	r11
	jr	eq,$9
	ldb	@r10,#%2E
	inc	r10,#1
$9:
	neg	r4
	jr	le,$12
$11:
	dec	r11,#1
	jr	lt,$12
	ldb	@r10,#%30
	inc	r10,#1
	djnz	r4,$11
$12:
	test	r11
	jr	le,$14
$13:
	ldb	rh3,@r2
	ldb	@r10,rh3
	inc	r10,#1
	inc	r2,#1
	djnz	r11,$13
$14:
	ret
pscien:
	push	@r15,#sign
	push	@r15,#decpt
	push	@r15,r11
	test	r9
	jr	ne,$15
	ld	@r15,#%0006
$15:
	WV	%FD4
	WV	%8003
	inc	r13,#8
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_ecvt
	inc	r15,#14
	test	sign
	jr	eq,$16
	ldb	@r10,#%2D
	inc	r10,#1
$16:
	cpb	@r2,#%30
	jr	ne,$17
	inc	decpt,#1
$17:
	ldb	rh3,@r2
	ldb	@r10,rh3
	inc	r2,#1
	ldb	%0001(r10),#%2E
	inc	r10,#2
	ld	r1,r11
	dec	r1,#1
	jr	le,$19
$18:
	ldb	rh3,@r2
	ldb	@r10,rh3
	inc	r2,#1
	inc	r10,#1
	djnz	r1,$18
$19:
	ldb	@r10,#%65
	inc	r10,#1
	ld	r3,decpt
	dec	r3,#1
	jr	ge,$20
	ldb	@r10,#%2D
	inc	r10,#1
	neg	r3
	jr	$21
$20:
	ldb	@r10,#%2B
	inc	r10,#1
$21:
	cp	r3,#%0064
	jr	lt,$22
	xor	r2,r2
	div	rr2,#%0064
	add	r3,#%0030
	ldb	@r10,rl3
	inc	r10,#1
	ld	r3,r2
$22:
	xor	r2,r2
	div	rr2,#%000A
	add	r3,#%0030
	ldb	@r10,rl3
	add	r2,#%0030
	ldb	%0001(r10),rl2
	inc	r10,#2
	ret
end pgen
I
sign:
I
WV	%0
decpt:
I
WV	%0
end fltpr_
