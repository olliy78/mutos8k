! RECONSTRUCTED (W8b): compiler-output form (c1 + c2) of the shipped libc.a member, written from its disassembly (z8kdis): c1's labels and debug lines
  (~name:=...) and inline data blocks stand where the symbol table of the member puts their first mention; the EPA (float) instructions stand as data
  words (WV).  The shipped c1 cannot be used (it dies on this input in the guest, see doc/userspace/wk_w8b.md) !
c_ module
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
X	csv	PR
X	cret	PR;
G	_ecvt	PR
~~ecvt:
E
	call	csv
~arg:=%4
~ndigits:=%C
~decpt:=%E
~sign:=%10
	push	@r15,#%0001
	push	@r15,%0010(r14)
	push	@r15,%000E(r14)
	push	@r15,%000C(r14)
	WV	%4FE4
	WV	%8003
	WV	%4
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_cvt
	inc	r15,#16
	jp	cret
end _ecvt
I
G	_fcvt	PR
~~fcvt:
E
	call	csv
~arg:=%4
~ndigits:=%C
~decpt:=%E
~sign:=%10
	push	@r15,#%0000
	push	@r15,%0010(r14)
	push	@r15,%000E(r14)
	push	@r15,%000C(r14)
	WV	%4FE4
	WV	%8003
	WV	%4
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_cvt
	inc	r15,#16
	jp	cret
end _fcvt
I
I	_cvt	PR
~~cvt:
E
	call	csv
~arg:=%4
~ndigits:=%C
~decpt:=%E
~sign:=%10
~eflag:=%12
~r2:=r13
~fi:=%FFEC
~fj:=%FFE4
~p:=r12
~p1:=r11
$DATA
$SECTION BSS_B
I
L10:
$REL	$+%50
$CODE
~buf:=L10
	dec	r15,#16
	test	%000C(r14)
	jr	pl,L11
	clr	%000C(r14)
L11:
	cp	%000C(r14),#%004F
	jr	lt,L12
	ld	%000C(r14),#%004E
L12:
	xor	r13,r13
	ld	r2,%0010(r14)
	clr	@r2
	ld	r12,#L10
	WV	%4FE4
	WV	%8003
	WV	%4
	WV	%8E00
	WV	%20
	jr	ge,L13
	ld	r2,%0010(r14)
	ld	@r2,#%0001
	WV	%8E04
	WV	%8090
	WV	%4FEC
	WV	%8003
	WV	%4
L13:
	ld	r2,r14
	add	r2,#%FFEC
	push	@r15,r2
	WV	%4FE4
	WV	%8003
	WV	%4
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_modf
	inc	r15,#10
	WV	%4FEC
	WV	%8003
	WV	%4
	ld	r11,#%50+L10
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	WV	%8E00
	WV	%20
	jr	eq,L14
	jr	L15
L9001:
	ld	r2,r14
	add	r2,#%FFEC
	push	@r15,r2
	WV	%4FE4
	WV	%8003
	WV	%FFEC
$DATA
$SECTION c__d
I
L6000:
WV %4024;WV %0;WV %0;WV %0
$CODE
	WV	%4F04
	WV	%40A3
	WV	L6000
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_modf
	inc	r15,#10
	WV	%4FEC
	WV	%8003
	WV	%FFE4
	dec	r11,#1
	ld	r2,r11
	WV	%4FE4
	WV	%8203
	WV	%FFE4
$DATA
$SECTION c__d
I
L6001:
WV %3F9E;WV %B851;WV %EB85;WV %1EB8
$CODE
	WV	%4F04
	WV	%4283
	WV	L6001
	WV	%4F04
	WV	%42B3
	WV	L6000
	WV	%8F50
	WV	%C001
	WV	%8E04
	WV	%C642
	WV	%8F20
	WV	%8421
	WV	%8F58
	WV	%C001
	ld	r4,r5
	ld	r3,r5
	add	r3,#%0030
	ldb	@r2,rl3
	inc	r13,#1
L15:
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	WV	%8E00
	WV	%20
	jr	ne,L9001
L17:
	cp	r11,#%50+L10
	jr	uge,L19
	ld	r2,r12
	inc	r12,#1
	ld	r3,r11
	inc	r11,#1
	ldb	rl4,@r3
	xorb	rh4,rh4
	ldb	@r2,rl4
	jr	L17
L14:
	WV	%4FE4
	WV	%8003
	WV	%4
	WV	%8E00
	WV	%20
	jr	le,L19
	jr	L21
L9003:
	WV	%4FE4
	WV	%8003
	WV	%FFE4
	WV	%4FEC
	WV	%8003
	WV	%4
	dec	r13,#1
L21:
	WV	%4FE4
	WV	%8003
	WV	%4
	WV	%4F04
	WV	%40B3
	WV	L6000
	WV	%4FEC
	WV	%8003
	WV	%FFE4
$DATA
$SECTION c__d
I
L6004:
WV %3FF0;WV %0;WV %0;WV %0
$CODE
	WV	%4F04
	WV	%8103
	WV	L6004
	WV	%8E00
	WV	%4120
	jr	lt,L9003
L19:
	ld	r11,%000C(r14)
	add	r11,#L10
	test	%0012(r14)
	jr	ne,L23
	add	r11,r13
L23:
	ld	r2,%000E(r14)
	ld	@r2,r13
	cp	r11,#L10
	jr	uge,L25
	clrb	L10
L9004:
	ld	r2,#L10
	jp	cret
L25:
	cp	r12,r11
	jr	ugt,L26
	cp	r12,#%50+L10
	jr	uge,L26
	WV	%4FE4
	WV	%8003
	WV	%4
	WV	%4F04
	WV	%40B3
	WV	L6000
	WV	%4FEC
	WV	%8003
	WV	%4
	ld	r2,r14
	add	r2,#%FFE4
	push	@r15,r2
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_modf
	inc	r15,#10
	WV	%4FEC
	WV	%8003
	WV	%4
	ld	r2,r12
	inc	r12,#1
	WV	%4FE4
	WV	%8203
	WV	%FFE4
	WV	%8F50
	WV	%C001
	WV	%8E04
	WV	%C642
	WV	%8F20
	WV	%8421
	WV	%8F58
	WV	%C001
	ld	r4,r5
	ld	r3,r5
	add	r3,#%0030
	ldb	@r2,rl3
	jr	L25
L26:
	cp	r11,#%50+L10
	jr	ult,L27
	clrb	%4F+L10
	jr	L9004
L27:
	ld	r12,r11
	ldb	rl2,@r11
	xorb	rh2,rh2
	inc	r2,#5
	ldb	@r11,rl2
	jr	L28
L9006:
	dec	r11,#1
	ld	r2,r11
	incb	@r2,#1
	jr	L28
L9008:
	ldb	@r11,#%30
	cp	r11,#L10
	jr	ugt,L9006
	ldb	@r11,#%31
	ld	r2,%000E(r14)
	inc	@r2,#1
	test	%0012(r14)
	jr	ne,L28
	cp	r12,#L10
	jr	ule,L33
	ldb	@r12,#%30
L33:
	inc	r12,#1
L28:
	ldb	rl2,@r11
	xorb	rh2,rh2
	cp	r2,#%0039
	jr	ugt,L9008
	clrb	@r12
	jr	L9004
end _cvt
I
end c_
