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
G	_malloc	PR
~~malloc:
E
call	csv
~mp:=%4
~size:=%6
~a:=r13
~bp:=r12
ld	r12,%4(FP)
jr	L4
L9001:
ld	r3,r12
sub	r3,%4(FP)
exts	rr2
div	rr2,#%4
ld	r2,r3
cp	r2,#%F
jr	ge	L5
ld	r0,@r12
cp	r0,%6(FP)
jr	lt	L6
ld	r13,%2(r12)
ld	r2,%2(r12)
add	r2,%6(FP)
ld	%2(r12),r2
ld	r2,@r12
sub	r2,%6(FP)
ld	@r12,r2
jr	ne	L8
L11:
inc	r12,#%4
ld	r2,r12
dec	r2,#%2
ld	r3,%2(r12)
ld	@r2,r3
ld	r2,r12
dec	r2,#%4
ld	r3,@r12
ld	@r2,r3
test	r3
jr	ne	L11
L8:
ld	r2,r13
L3:
jp	cret
L6:
inc	r12,#%4
L4:
test	@r12
jr	ne	L9001
L5:
xor	r2,r2
jr	L3
end _malloc
G	_mfree	PR
~~mfree:
E
call	csv
~mp:=%4
~size:=%6
ld	r13,%8(FP)
~a:=r13
~bp:=r12
~t:=r11
ld	r12,%4(FP)
cp	r12,#_coremap
jr	ne	L16
testb	_runin
jr	eq	L16
clrb	_runin
push	@SP,#_runin
call	_wakeup
inc	SP,#%2
jr	L16
L9003:
test	@r12
jr	eq	L17
inc	r12,#%4
L16:
ld	r0,%2(r12)
cp	r0,r13
jr	ule	L9003
L17:
cp	r12,%4(FP)
jr	ule	L19
ld	r2,-%2(r12)
add	r2,-%4(r12)
cp	r2,r13
jr	ne	L19
ld	r2,r12
dec	r2,#%4
ld	r3,@r2
add	r3,%6(FP)
ld	@r2,r3
ld	r2,r13
add	r2,%6(FP)
cp	r2,%2(r12)
jr	ne	L14
ld	r2,r12
dec	r2,#%4
ld	r3,@r2
add	r3,@r12
L9004:
ld	@r2,r3
test	@r12
jr	eq	L14
inc	r12,#%4
ld	r2,r12
dec	r2,#%2
ld	r3,%2(r12)
ld	@r2,r3
ld	r2,r12
dec	r2,#%4
ld	r3,@r12
jr	L9004
L19:
ld	r2,r13
add	r2,%6(FP)
cp	r2,%2(r12)
jr	ne	L24
test	@r12
jr	eq	L24
ld	r2,%2(r12)
sub	r2,%6(FP)
ld	%2(r12),r2
ld	r2,@r12
add	r2,%6(FP)
ld	@r12,r2
jr	L14
L24:
test	%6(FP)
jr	eq	L14
L29:
ld	r3,r12
sub	r3,%4(FP)
exts	rr2
div	rr2,#%4
ld	r2,r3
cp	r2,#%F
jr	le	L30
push	@SP,#L31
call	_panic
inc	SP,#%2
L30:
ld	r11,%2(r12)
ld	%2(r12),r13
ld	r13,r11
ld	r11,@r12
ld	r2,%6(FP)
ld	@r12,r2
inc	r12,#%4
ld	r2,r11
ld	%6(FP),r11
test	r11
jr	ne	L29
L14:
jp	cret
end _mfree
I
L31:
BV %6D;BV %61;BV %70;BV %20;BV %6F;BV %76;BV %65;BV %72;BV %66;BV %6C;BV %6F;BV %77;BV %A;BV %0
end c_
