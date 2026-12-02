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
G	_readi	PR
~~readi:
E
call	csv
ld	r13,%4(FP)
~ip:=r13
dec	SP,#%10
~bp:=%FFF2
~dev:=%FFF0
~lbn:=%FFEC
~bn:=%FFE8
~diff:=%FFE4
~on:=r12
~n:=r11
~type:=r10
test	%28+_u
jp	eq	L3
testl	%2A+_u
jr	pl	L4
ldb	%13+_u,#%16
jp	L3
L4:
setb	@r13,#%2
ld	r2,%14(r13)
ld	-%10(FP),r2
ld	r10,%6(r13)
and	r10,#-%1000
cp	r10,#%2000
jr	eq	L6000
cp	r10,#%3000
jr	ne	L8
L6000:
push	@SP,-%10(FP)
ld	r2,-%10(FP)
srl	r2,#%8
ld	r3,r2
mult	rr2,#%E
ld	r2,r3
add	r2,#%4+_cdevsw
ld	r3,@r2
call	@r3
inc	SP,#%2
jp	L3
L8:
ldl	rr2,%2A+_u
ld	r4,#-%9
sdal	rr2,r4
ldl	-%18(FP),rr2
ldl	-%14(FP),rr2
ld	r12,%2C+_u
and	r12,#%1FF
push	@SP,%28+_u
ld	r2,#%200
sub	r2,r12
push	@SP,r2
call	_min
inc	SP,#%4
ld	r11,r2
cp	r10,#%6000
jr	eq	L9
cp	r10,#%7000
jr	eq	L9
ldl	rr2,%E(r13)
subl	rr2,%2A+_u
ldl	-%1C(FP),rr2
jr	mi	L3
jr	eq	L3
ld	r3,r11
exts	rr2
cpl	rr2,-%1C(FP)
jr	le	L10
ld	r11,-%1A(FP)
L10:
push	@SP,#%1
pushl	@SP,-%18(FP)
push	@SP,r13
call	_bmap
inc	SP,#%8
ldl	-%18(FP),rr2
testb	%13+_u
jr	ne	L3
ld	r2,%2(r13)
ld	-%10(FP),r2
jr	L11
L9:
ldl	rr2,-%18(FP)
addl	rr2,#%1
ldl	_rablock,rr2
L11:
testl	-%18(FP)
jr	pl	L12
call	_geteblk
ld	-%E(FP),r2
push	@SP,r2
call	_clrbuf
inc	SP,#%2
jr	L13
L12:
ldl	rr2,%46(r13)
addl	rr2,#%1
cpl	rr2,-%14(FP)
jr	ne	L14
pushl	@SP,_rablock
pushl	@SP,-%18(FP)
push	@SP,-%10(FP)
call	_breada
inc	SP,#%A
jr	L9000
L14:
pushl	@SP,-%18(FP)
push	@SP,-%10(FP)
call	_bread
inc	SP,#%6
L9000:
ld	-%E(FP),r2
L13:
ldl	rr2,-%14(FP)
ldl	%46(r13),rr2
ld	r2,-%E(FP)
add	r2,#%16
ld	r3,#%200
sub	r3,@r2
push	@SP,r3
push	@SP,r11
call	_min
inc	SP,#%4
ld	r11,r2
test	r11
jr	eq	L16
push	@SP,#%1
push	@SP,r11
ld	r2,-%E(FP)
inc	r2,#%E
ld	r3,@r2
add	r3,r12
push	@SP,r3
call	_iomove
inc	SP,#%6
L16:
push	@SP,-%E(FP)
call	_brelse
inc	SP,#%2
testb	%13+_u
jr	ne	L3
test	%28+_u
jr	eq	L3
test	r11
jr	eq	L3
jp	pl	L8
L3:
jp	cret
end _readi
G	_writei	PR
~~writei:
E
call	csv
ld	r13,%4(FP)
~ip:=r13
dec	SP,#%8
~bp:=%FFF2
~dev:=%FFF0
~bn:=%FFEC
~n:=r12
~on:=r11
~type:=r10
testl	%2A+_u
jr	pl	L20
ldb	%13+_u,#%16
jp	L19
L20:
ld	r2,%14(r13)
ld	-%10(FP),r2
ld	r10,%6(r13)
and	r10,#-%1000
cp	r10,#%2000
jr	eq	L6003
cp	r10,#%3000
jr	ne	L21
L6003:
ldb	rl2,@r13
xorb	rh2,rh2
or	r2,#%42
ldb	@r13,rl2
push	@SP,-%10(FP)
ld	r2,-%10(FP)
srl	r2,#%8
ld	r3,r2
mult	rr2,#%E
ld	r2,r3
add	r2,#%6+_cdevsw
ld	r3,@r2
call	@r3
inc	SP,#%2
jr	L19
L21:
test	%28+_u
jr	eq	L19
L24:
ldl	rr2,%2A+_u
ld	r4,#-%9
sdal	rr2,r4
ldl	-%14(FP),rr2
ld	r11,%2C+_u
and	r11,#%1FF
push	@SP,%28+_u
ld	r2,#%200
sub	r2,r11
push	@SP,r2
call	_min
inc	SP,#%4
ld	r12,r2
cp	r10,#%6000
jr	eq	L25
cp	r10,#%7000
jr	eq	L25
push	@SP,#%0
pushl	@SP,-%14(FP)
push	@SP,r13
call	_bmap
inc	SP,#%8
ldl	-%14(FP),rr2
testl	rr2
jr	mi	L19
ld	r2,%2(r13)
ld	-%10(FP),r2
L25:
cp	r12,#%200
jr	ne	L26
pushl	@SP,-%14(FP)
push	@SP,-%10(FP)
call	_getblk
jr	L9002
L26:
pushl	@SP,-%14(FP)
push	@SP,-%10(FP)
call	_bread
L9002:
inc	SP,#%6
ld	-%E(FP),r2
push	@SP,#%0
push	@SP,r12
ld	r2,-%E(FP)
inc	r2,#%E
ld	r3,@r2
add	r3,r11
push	@SP,r3
call	_iomove
inc	SP,#%6
testb	%13+_u
jr	eq	L28
push	@SP,-%E(FP)
call	_brelse
jr	L9003
L28:
push	@SP,-%E(FP)
call	_bdwrite
L9003:
inc	SP,#%2
ldl	rr0,%2A+_u
cpl	rr0,%E(r13)
jr	le	L30
cp	r10,#%4000
jr	eq	L6004
cp	r10,#-%8000
jr	ne	L30
L6004:
ldl	rr2,%2A+_u
ldl	%E(r13),rr2
L30:
ldb	rl2,@r13
xorb	rh2,rh2
or	r2,#%42
ldb	@r13,rl2
testb	%13+_u
jr	ne	L19
test	%28+_u
jr	ne	L24
L19:
jp	cret
end _writei
G	_max	PR
~~max:
E
call	csv
~a:=%4
~b:=%6
ld	r0,%4(FP)
cp	r0,%6(FP)
jr	ule	L34
ld	r2,r0
L33:
jp	cret
L34:
ld	r2,%6(FP)
jr	L33
end _max
G	_min	PR
~~min:
E
call	csv
~a:=%4
~b:=%6
ld	r0,%4(FP)
cp	r0,%6(FP)
jr	uge	L38
ld	r2,r0
L37:
jp	cret
L38:
ld	r2,%6(FP)
jr	L37
end _min
G	_iomove	PR
~~iomove:
E
call	csv
ld	r13,%4(FP)
~cp:=r13
ld	r12,%6(FP)
~n:=r12
~flag:=%8
~t:=r11
test	r12
jr	eq	L41
ldb	rl2,%12+_u
xorb	rh2,rh2
cp	r2,#%1
jr	eq	L42
ld	r2,r12
and	r2,#%1
jr	ne	L42
ld	r2,r13
and	r2,#%1
jr	ne	L42
ld	r2,%26+_u
and	r2,#%1
jr	ne	L42
test	%8(FP)
jr	ne	L43
push	@SP,r12
push	@SP,r13
push	@SP,%26+_u
call	_copyin
jr	L9005
L43:
push	@SP,r12
push	@SP,%26+_u
push	@SP,r13
call	_copyout
L9005:
inc	SP,#%6
ld	r11,r2
test	r11
jr	eq	L45
ldb	%13+_u,#%E
jr	L41
L45:
ld	r2,%26+_u
add	r2,r12
ld	%26+_u,r2
ldl	rr2,%2A+_u
ld	r5,r12
exts	rr4
addl	rr2,rr4
ldl	%2A+_u,rr2
ld	r2,%28+_u
sub	r2,r12
ld	%28+_u,r2
jr	L41
L42:
test	%8(FP)
jr	ne	L53
L49:
call	_cpass
ld	r11,r2
test	r11
jr	mi	L41
ld	r2,r13
inc	r13,#%1
ld	r3,r11
ldb	@r2,rl3
dec	r12,#%1
jr	ne	L49
jr	L41
L53:
ld	r2,r13
inc	r13,#%1
ldb	rl0,@r2
xorb	rh0,rh0
push	@SP,r0
call	_passc
inc	SP,#%2
test	r2
jr	mi	L41
djnz	r12,L53
L41:
jp	cret
end _iomove
I
end c_
