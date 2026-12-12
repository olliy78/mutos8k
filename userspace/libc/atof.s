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
G	_atof	PR
~~atof:
E
	call	csv
~p:=r13
~c:=r12
~fl:=%FFEC
~flexp:=%FFE4
~exp5:=%FFDC
$DATA
$SECTION c__d
I
L6000:
WV %4340;WV %0;WV %0;WV %0
$CODE
~big:=%FFD4
~nd:=%FFD2
~eexp:=r11
~exp:=r10
~neg:=r9
~negexp:=r8
~bexp:=%FFD0
	ld	r13,%0004(r14)
	sub	r15,#%0024
	WV	%4F04
	WV	%8003
	WV	L6000
	WV	%4FEC
	WV	%8003
	WV	%FFD4
	ldk	r9,#1
L4:
	ld	r2,r13
	inc	r13,#1
	ldb	rl3,@r2
	xorb	rh3,rh3
	ld	r12,r3
	cp	r12,#%0020
	jr	eq,L4
	cp	r12,#%002D
	jr	ne,L6
	ld	r9,#%FFFF
	jr	L7
L6:
	cp	r12,#%002B
	jr	eq,L7
	dec	r13,#1
L7:
	xor	r10,r10
	WV	%8E04
	WV	%0
	WV	%4FEC
	WV	%8003
	WV	%FFEC
	clr	%FFD2(r14)
	jr	L10
L9001:
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	WV	%4FE4
	WV	%8103
	WV	%FFD4
	WV	%8E00
	WV	%4120
	jr	ge,L12
$DATA
$SECTION c__d
I
L6001:
WV %4024;WV %0;WV %0;WV %0
$CODE
	WV	%4F04
	WV	%8003
	WV	L6001
	WV	%4FE4
	WV	%40B3
	WV	%FFEC
	ld	r5,r12
	add	r5,#%FFD0
	exts	rr4
	WV	%8F28
	WV	%8421
	WV	%8E14
	WV	%8200
	WV	%8E04
	WV	%4180
	WV	%4FEC
	WV	%8003
	WV	%FFEC
	jr	L13
L12:
	inc	r10,#1
L13:
	inc	%FFD2(r14),#1
L10:
	ld	r2,r13
	inc	r13,#1
	ldb	rl3,@r2
	xorb	rh3,rh3
	ld	r12,r3
	bitb	%1+__ctype_(r12),#2
	jr	ne,L9001
	cp	r12,#%002E
	jr	ne,L14
	jr	L15
L9003:
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	WV	%4FE4
	WV	%8103
	WV	%FFD4
	WV	%8E00
	WV	%4120
	jr	ge,L17
	WV	%4F04
	WV	%8003
	WV	L6001
	WV	%4FE4
	WV	%40B3
	WV	%FFEC
	ld	r5,r12
	add	r5,#%FFD0
	exts	rr4
	WV	%8F28
	WV	%8421
	WV	%8E14
	WV	%8200
	WV	%8E04
	WV	%4180
	WV	%4FEC
	WV	%8003
	WV	%FFEC
	dec	r10,#1
L17:
	inc	%FFD2(r14),#1
L15:
	ld	r2,r13
	inc	r13,#1
	ldb	rl3,@r2
	xorb	rh3,rh3
	ld	r12,r3
	bitb	%1+__ctype_(r12),#2
	jr	ne,L9003
L14:
	ldk	r8,#1
	xor	r11,r11
	cp	r12,#%0045
	jr	eq,L6003
	cp	r12,#%0065
	jr	ne,L18
L6003:
	ld	r2,r13
	inc	r13,#1
	ldb	rl3,@r2
	xorb	rh3,rh3
	ld	r12,r3
	cp	r12,#%002B
	jr	eq,L23
	cp	r12,#%002D
	jr	ne,L21
	ld	r8,#%FFFF
	jr	L23
L21:
	dec	r13,#1
	jr	L23
L9005:
	ld	r3,r11
	mult	rr2,#%000A
	ld	r2,r3
	ld	r11,r3
	add	r11,r12
	add	r11,#%FFD0
L23:
	ld	r2,r13
	inc	r13,#1
	ldb	rl3,@r2
	xorb	rh3,rh3
	ld	r12,r3
	bitb	%1+__ctype_(r12),#2
	jr	ne,L9005
	test	r8
	jr	pl,L25
	ld	r2,r11
	neg	r2
	ld	r11,r2
L25:
	add	r10,r11
L18:
	ldk	r8,#1
	test	r10
	jr	pl,L26
	ld	r8,#%FFFF
	ld	r2,r10
	neg	r2
	ld	r10,r2
L26:
	ld	r3,r10
	mult	rr2,r8
	ld	r2,r3
	add	r2,%FFD2(r14)
	cp	r2,#%FED4
	jr	ge,L27
	WV	%8E04
	WV	%0
	WV	%4FEC
	WV	%8003
	WV	%FFEC
	xor	r10,r10
L27:
$DATA
$SECTION c__d
I
L6004:
WV %3FF0;WV %0;WV %0;WV %0
$CODE
	WV	%4F04
	WV	%8003
	WV	L6004
	WV	%4FEC
	WV	%8003
	WV	%FFE4
$DATA
$SECTION c__d
I
L6005:
WV %4014;WV %0;WV %0;WV %0
$CODE
	WV	%4F04
	WV	%8003
	WV	L6005
	WV	%4FEC
	WV	%8003
	WV	%FFDC
	ld	%FFD0(r14),r10
	jr	L28
L9007:
	WV	%4FE4
	WV	%8003
	WV	%FFDC
	WV	%8E04
	WV	%40B0
	WV	%4FEC
	WV	%8003
	WV	%FFDC
L28:
	bit	r10,#0
	jr	eq,L30
	WV	%4FE4
	WV	%8003
	WV	%FFE4
	WV	%4FE4
	WV	%40B3
	WV	%FFDC
	WV	%4FEC
	WV	%8003
	WV	%FFE4
L30:
	sra	r10,#1
	jr	ne,L9007
	test	r8
	jr	pl,L31
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	WV	%4FE4
	WV	%40A3
	WV	%FFE4
	jr	L9008
L31:
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	WV	%4FE4
	WV	%40B3
	WV	%FFE4
L9008:
	WV	%4FEC
	WV	%8003
	WV	%FFEC
	ld	r3,r8
	mult	rr2,%FFD0(r14)
	push	@r15,r3
	dec	r15,#8
	WV	%FFC
	WV	%8003
	call	_ldexp
	inc	r15,#10
	WV	%4FEC
	WV	%8003
	WV	%FFEC
	test	r9
	jr	pl,L33
	WV	%8E04
	WV	%8090
	WV	%4FEC
	WV	%8003
	WV	%FFEC
L33:
	WV	%4FE4
	WV	%8003
	WV	%FFEC
	jp	cret
end _atof
I
end c_
