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
X	_rablock	long
X	_callout	A[%36 B]
G	_bmap	PR
~~bmap:
E
call	csv
ld	r13,%4(FP)
~ip:=r13
~bn:=%6
~rwflg:=%A
dec	SP,#%10
~i:=r12
~bp:=%FFF2
~nbp:=%FFF0
~j:=%FFEE
~sh:=%FFEC
~nb:=%FFE8
~bap:=%FFE6
~dev:=%FFE4
testl	%6(FP)
jr	pl	L4
L9011:
ldb	%13+_u,#%1B
L9013:
xor	r3,r3
exts	rr2
jr	L3
L9001:
ld	r12,%8(FP)
ld	r2,r12
sla	r2,#%2
add	r2,r13
add	r2,#%12
ldl	rr4,@r2
ldl	-%18(FP),rr4
testl	rr4
jr	ne	L6
cp	%A(FP),#%1
jr	eq	L6000
push	@SP,-%1C(FP)
call	_alloc
inc	SP,#%2
ld	-%E(FP),r2
test	r2
jr	ne	L7
L6000:
ldl	rr2,#%FFFFFFFF
jr	L3
L7:
ld	r2,-%E(FP)
inc	r2,#%10
ldl	rr4,@r2
ldl	-%18(FP),rr4
push	@SP,-%E(FP)
call	_bdwrite
inc	SP,#%2
ld	r2,r12
sla	r2,#%2
add	r2,r13
add	r2,#%12
ldl	rr4,-%18(FP)
ldl	@r2,rr4
ldb	rl2,@r13
xorb	rh2,rh2
or	r2,#%42
ldb	@r13,rl2
L6:
cp	r12,#%9
jr	ge	L8
ld	r2,r12
sla	r2,#%2
add	r2,r13
add	r2,#%16
L9008:
ldl	rr4,@r2
ldl	_rablock,rr4
L8:
ldl	rr2,-%18(FP)
L3:
jp	cret
L4:
ld	r2,%2(r13)
ld	-%1C(FP),r2
xor	r0,r0
ld	r1,r0
ldl	_rablock,rr0
ldl	rr2,%6(FP)
ldk	r1,#%A
cpl	rr2,rr0
jr	lt	L9001
clr	-%14(FP)
ldk	r3,#%1
exts	rr2
ldl	-%18(FP),rr2
ldl	rr2,%6(FP)
subl	rr2,#%A
ldl	%6(FP),rr2
ld	-%12(FP),#%3
jr	L9
L9003:
jr	eq	L10
inc	-%14(FP),#%7
ldl	rr2,-%18(FP)
slal	rr2,#%7
ldl	-%18(FP),rr2
ldl	rr0,%6(FP)
cpl	rr0,rr2
jr	lt	L10
ldl	rr2,rr0
subl	rr2,-%18(FP)
ldl	%6(FP),rr2
dec	-%12(FP),#%1
L9:
test	-%12(FP)
jr	pl	L9003
L10:
test	-%12(FP)
jp	eq	L9011
ldk	r2,#%D
sub	r2,-%12(FP)
sla	r2,#%2
add	r2,r13
add	r2,#%12
ldl	rr4,@r2
ldl	-%18(FP),rr4
testl	rr4
jp	ne	L15
cp	%A(FP),#%1
jr	eq	L6000
push	@SP,-%1C(FP)
call	_alloc
inc	SP,#%2
ld	-%E(FP),r2
test	r2
jp	eq	L6000
inc	r2,#%10
ldl	rr4,@r2
ldl	-%18(FP),rr4
push	@SP,-%E(FP)
call	_bdwrite
inc	SP,#%2
ldk	r2,#%D
sub	r2,-%12(FP)
sla	r2,#%2
add	r2,r13
add	r2,#%12
ldl	rr4,-%18(FP)
ldl	@r2,rr4
ldb	rl2,@r13
xorb	rh2,rh2
or	r2,#%42
ldb	@r13,rl2
jr	L15
L9006:
pushl	@SP,-%18(FP)
push	@SP,-%1C(FP)
call	_bread
inc	SP,#%6
ld	-%E(FP),r2
bit	@r2,#%2
jr	eq	L18
push	@SP,r2
call	_brelse
inc	SP,#%2
jp	L9013
L18:
ld	r2,-%E(FP)
inc	r2,#%E
ld	r3,@r2
ld	-%1A(FP),r3
dec	-%14(FP),#%7
ldl	rr2,%6(FP)
ld	r4,-%14(FP)
neg	r4
sdal	rr2,r4
ld	r12,r3
and	r12,#%7F
ld	r2,r12
sla	r2,#%2
add	r2,-%1A(FP)
ldl	rr4,@r2
ldl	-%18(FP),rr4
testl	rr4
jr	ne	L19
cp	%A(FP),#%1
jr	eq	L6002
push	@SP,-%1C(FP)
call	_alloc
inc	SP,#%2
ld	-%10(FP),r2
test	r2
jr	ne	L20
L6002:
push	@SP,-%E(FP)
call	_brelse
inc	SP,#%2
jp	L6000
L20:
ld	r2,-%10(FP)
inc	r2,#%10
ldl	rr4,@r2
ldl	-%18(FP),rr4
push	@SP,-%10(FP)
call	_bdwrite
inc	SP,#%2
ld	r2,r12
sla	r2,#%2
add	r2,-%1A(FP)
ldl	rr4,-%18(FP)
ldl	@r2,rr4
push	@SP,-%E(FP)
call	_bdwrite
jr	L9004
L19:
push	@SP,-%E(FP)
call	_brelse
L9004:
inc	SP,#%2
inc	-%12(FP),#%1
L15:
cp	-%12(FP),#%3
jr	le	L9006
cp	r12,#%7F
jp	ge	L8
ld	r2,r12
sla	r2,#%2
add	r2,-%1A(FP)
inc	r2,#%4
jp	L9008
end _bmap
G	_passc	PR
~~passc:
E
call	csv
ld	r13,%4(FP)
~c:=r13
~id:=r12
ldb	rl2,%12+_u
xorb	rh2,rh2
ld	r12,r2
cp	r12,#%1
jr	ne	L26
ld	r2,%26+_u
ld	r3,r13
ldb	@r2,rl3
L27:
dec	%28+_u,#%1
ldl	rr2,%2A+_u
addl	rr2,#%1
ldl	%2A+_u,rr2
inc	%26+_u,#%1
test	%28+_u
jr	ne	L6003
L9014:
ld	r2,#-%1
L25:
jp	cret
L26:
push	@SP,r13
push	@SP,%26+_u
call	_subyte
inc	SP,#%4
test	r2
jr	pl	L27
ldb	%13+_u,#%E
jr	L9014
L6003:
xor	r2,r2
jr	L25
end _passc
G	_cpass	PR
~~cpass:
E
call	csv
~c:=r13
~id:=r12
test	%28+_u
jr	ne	L32
L9017:
ld	r2,#-%1
jr	L31
L9016:
ld	r2,%26+_u
ldb	rl3,@r2
xorb	rh3,rh3
ld	r13,r3
L34:
dec	%28+_u,#%1
ldl	rr2,%2A+_u
addl	rr2,#%1
ldl	%2A+_u,rr2
inc	%26+_u,#%1
ld	r2,r13
and	r2,#%FF
L31:
jp	cret
L32:
ldb	rl2,%12+_u
xorb	rh2,rh2
ld	r12,r2
cp	r12,#%1
jr	eq	L9016
push	@SP,%26+_u
call	_fubyte
inc	SP,#%2
ld	r13,r2
test	r13
jr	pl	L34
ldb	%13+_u,#%E
jr	L9017
end _cpass
G	_nodev	PR
~~nodev:
E
call	csv
ldb	%13+_u,#%13
jp	cret
end _nodev
G	_nulldev	PR
~~nulldev:
E
ret
end _nulldev
G	_bcopy	PR
~~bcopy:
E
call	csv
~from:=%4
~to:=%6
ld	r13,%8(FP)
~count:=r13
~f:=r12
~t:=r11
ld	r12,%4(FP)
ld	r11,%6(FP)
L47:
ld	r2,r11
inc	r11,#%1
ld	r3,r12
inc	r12,#%1
ldb	rl4,@r3
xorb	rh4,rh4
ldb	@r2,rl4
dec	r13,#%1
jr	ne	L47
jp	cret
end _bcopy
G	_timeout	PR
~~timeout:
E
call	csv
~fun:=%4
~arg:=%6
~tim:=%8
dec	SP,#%2
~p1:=r13
~p2:=r12
~t:=r11
~s:=%FFF2
ld	r11,%8(FP)
ld	r13,#_callout
call	_spl7
ld	-%E(FP),r2
jr	L51
L9019:
ld	r0,@r13
cp	r0,r11
jr	gt	L52
sub	r11,r0
inc	r13,#%6
L51:
test	%4(r13)
jr	ne	L9019
L52:
cp	r13,#%36+_callout
jr	c	L53
push	@SP,#L54
call	_panic
inc	SP,#%2
L53:
ld	r2,@r13
sub	r2,r11
ld	@r13,r2
ld	r12,r13
jr	L55
L9021:
inc	r12,#%6
L55:
test	%4(r12)
jr	ne	L9021
jr	L57
L9023:
ld	r2,@r12
ld	%6(r12),r2
ld	r2,%4(r12)
ld	%A(r12),r2
ld	r2,%2(r12)
ld	%8(r12),r2
dec	r12,#%6
L57:
cp	r12,r13
jr	uge	L9023
ld	@r13,r11
ld	r2,%4(FP)
ld	%4(r13),r2
ld	r2,%6(FP)
ld	%2(r13),r2
push	@SP,-%E(FP)
call	_splx
inc	SP,#%2
jp	cret
end _timeout
I
L54:
BV %54;BV %69;BV %6D;BV %65;BV %6F;BV %75;BV %74;BV %20;BV %74;BV %61;BV %62;BV %6C;BV %65;BV %20
BV %6F;BV %76;BV %65;BV %72;BV %66;BV %6C;BV %6F;BV %77;BV %0
end c_
