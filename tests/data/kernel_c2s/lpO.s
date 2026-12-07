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
G	_lpopen	PR
~~lpopen:
E
call	csv
~dev:=%4
~d:=r13
~lp:=r12
ld	r13,%4(FP)
and	r13,#%3
cp	r13,_nlp
jr	ge	L6000
cp	r13,#%2
jr	ge	L6000
ld	r3,r13
mult	rr2,#%1A
ld	r2,r3
ld	r12,r3
add	r12,#_lpt
ldb	rl2,%6(r12)
xorb	rh2,rh2
testb	rl2
jr	eq	L4
L6000:
ldb	%13+_u,#%5
jr	L3
L4:
ld	r2,%4(FP)
and	r2,#%3F
set	r2,#%3
ldb	%6(r12),rl2
ldb	%7(r12),#%4
ld	%10(r12),#%84
ld	%E(r12),#%42
ld	r2,r13
sla	r2,#%7
add	r2,#_lpbuf
ld	%14(r12),r2
ld	r3,r13
mult	rr2,#%E
ld	r2,r3
add	r2,#_lpmbx
ld	%16(r12),r2
clrb	%18(r12)
ldb	rl2,%6(r12)
xorb	rh2,rh2
and	r2,#%4
jr	ne	L3
push	@SP,#%C
push	@SP,r13
call	_lpcanon
inc	SP,#%4
L3:
jp	cret
end _lpopen
G	_lpclose	PR
~~lpclose:
E
call	csv
~dev:=%4
~d:=r13
~lp:=r12
ld	r13,%4(FP)
and	r13,#%3
ld	r3,r13
mult	rr2,#%1A
ld	r2,r3
ld	r12,r3
add	r12,#_lpt
ldb	rl2,%6(r12)
xorb	rh2,rh2
and	r2,#%4
jr	ne	L9
push	@SP,#%C
push	@SP,r13
call	_lpcanon
inc	SP,#%4
jr	L10
L9:
clr	%C(r12)
L10:
call	_spl4
ldb	rl2,%6(r12)
xorb	rh2,rh2
and	r2,#%80
cp	r2,#%80
jr	ne	L11
setb	%6(r12),#%6
push	@SP,#%21
push	@SP,r12
call	_sleep
inc	SP,#%4
jr	L12
L11:
push	@SP,r13
call	_lpoutpu
inc	SP,#%2
setb	%6(r12),#%7
L12:
ldb	rl2,%6(r12)
xorb	rh2,rh2
and	r2,#%80
cp	r2,#%80
jr	ne	L13
setb	%6(r12),#%6
push	@SP,#%21
push	@SP,r12
call	_sleep
inc	SP,#%4
L13:
call	_spl0
clrb	%6(r12)
jp	cret
end _lpclose
G	_lpwrite	PR
~~lpwrite:
E
call	csv
~dev:=%4
~d:=r13
~c:=r12
~lp:=r11
ld	r13,%4(FP)
and	r13,#%3
ld	r3,r13
mult	rr2,#%1A
ld	r2,r3
ld	r11,r3
add	r11,#_lpt
L17:
test	%28+_u
jr	eq	L18
call	_spl4
jr	L19
L9001:
setb	%6(r11),#%7
push	@SP,r13
call	_lpoutpu
inc	SP,#%2
L19:
cp	@r11,#%82
jr	le	L20
ldb	rl2,%6(r11)
xorb	rh2,rh2
and	r2,#%80
jr	eq	L9001
setb	%6(r11),#%6
push	@SP,#%21
push	@SP,r11
call	_sleep
inc	SP,#%4
testb	%13+_u
jr	eq	L19
ld	r2,%28+_u
ld	r3,@r11
add	r3,%12(r11)
add	r2,r3
ld	%28+_u,r2
L23:
push	@SP,r11
call	_getc
inc	SP,#%2
test	r2
jr	mi	L16
jr	L23
L20:
call	_spl0
ld	r2,%26+_u
inc	%26+_u,#%1
push	@SP,r2
call	_fubyte
inc	SP,#%2
ld	r12,r2
test	r12
jr	pl	L25
ldb	%13+_u,#%E
L18:
call	_spl4
ldb	rl2,%6(r11)
xorb	rh2,rh2
and	r2,#%80
cp	r2,#%80
jr	ne	L26
setb	%6(r11),#%6
push	@SP,#%21
push	@SP,r11
call	_sleep
inc	SP,#%4
L26:
ldb	rl2,%6(r11)
xorb	rh2,rh2
and	r2,#%80
jr	ne	L27
test	@r11
jr	eq	L27
push	@SP,r13
call	_lpoutpu
inc	SP,#%2
setb	%6(r11),#%7
L27:
call	_spl0
L16:
jp	cret
L25:
dec	%28+_u,#%1
call	_spl4
push	@SP,r12
push	@SP,r13
call	_lpcanon
inc	SP,#%4
call	_spl0
jr	L17
end _lpwrite
G	_lpcanon	PR
~~lpcanon:
E
call	csv
ld	r13,%4(FP)
~dev:=r13
ld	r12,%6(FP)
~c:=r12
~lp:=r11
ld	r3,r13
mult	rr2,#%1A
ld	r2,r3
ld	r11,r3
add	r11,#_lpt
bitb	%6(r11),#%4
jr	eq	L31
cp	r12,#%61
jr	lt	L32
cp	r12,#%7A
jr	gt	L32
add	r12,#-%20
jr	L31
L9003:
cp	r12,#%A
jr	eq	L6002
cp	r12,#%C
jr	ne	L43
L6002:
push	@SP,r11
push	@SP,r12
call	_putc
inc	SP,#%4
ldk	r12,#%D
L43:
push	@SP,r11
push	@SP,r12
call	_putc
inc	SP,#%4
L30:
jp	cret
L32:
ld	r2,r12
cp	r2,#%60
jr	eq	L39
cp	r2,#%7B
jr	eq	L36
cp	r2,#%7C
jr	eq	L40
cp	r2,#%7D
jr	eq	L38
cp	r2,#%7E
jr	eq	L41
jr	L31
L36:
ld	r12,#%28
jr	L37
L38:
ld	r12,#%29
jr	L37
L39:
ld	r12,#%27
jr	L37
L40:
ld	r12,#%21
jr	L37
L41:
ld	r12,#%5E
L37:
push	@SP,r12
push	@SP,r13
call	_lpcanon
inc	SP,#%4
dec	%8(r11),#%1
ld	r12,#%2D
L31:
bitb	%6(r11),#%2
jr	ne	L9003
ld	r2,r12
cp	r2,#%8
jr	eq	L58
cp	r2,#%9
jr	eq	L51
cp	r2,#%A
jr	eq	L52
cp	r2,#%C
jr	eq	L54
cp	r2,#%D
jr	eq	L57
cp	r2,#%20
jr	eq	L50
ld	r0,%8(r11)
cp	r0,%A(r11)
jr	ge	L47
bitb	%6(r11),#%5
jr	eq	L48
L50:
inc	%8(r11),#%1
jr	L30
L51:
ld	r2,%8(r11)
inc	r2,#%8
ldb	rl3,%7(r11)
xorb	rh3,rh3
sub	r2,r3
and	r2,#-%8
ldb	rl3,%7(r11)
add	r2,r3
L9006:
ld	%8(r11),r2
jr	L30
L52:
inc	%C(r11),#%1
ld	r0,%C(r11)
cp	r0,%E(r11)
jr	lt	L54
ldk	r12,#%C
L54:
clr	%A(r11)
test	%C(r11)
jr	eq	L57
push	@SP,r11
push	@SP,r12
call	_putc
inc	SP,#%4
cp	r12,#%C
jr	ne	L57
clr	%C(r11)
L57:
push	@SP,r11
push	@SP,#%D
call	_putc
inc	SP,#%4
ldb	rl2,%7(r11)
xorb	rh2,rh2
jr	L9006
L58:
ldb	rl2,%7(r11)
xorb	rh2,rh2
cp	r2,%8(r11)
jp	ge	L30
dec	%8(r11),#%1
jp	L30
L48:
push	@SP,r11
push	@SP,#%D
call	_putc
inc	SP,#%4
clr	%A(r11)
L47:
ld	r0,%8(r11)
cp	r0,%10(r11)
jr	ge	L50
jr	L61
L9005:
push	@SP,r11
push	@SP,#%20
call	_putc
inc	SP,#%4
inc	%A(r11),#%1
L61:
ld	r0,%8(r11)
cp	r0,%A(r11)
jr	gt	L9005
push	@SP,r11
push	@SP,r12
call	_putc
inc	SP,#%4
inc	%A(r11),#%1
jr	L50
end _lpcanon
G	_lpoutpu	PR
~~lpoutput:
E
call	csv
ld	r13,%4(FP)
~dev:=r13
~lp:=r12
~c:=r11
~n:=r10
~cp:=r9
ld	r3,r13
mult	rr2,#%1A
ld	r2,r3
ld	r12,r3
add	r12,#_lpt
ld	r9,%14(r12)
xor	r10,r10
L66:
cp	r10,#%80
jr	ge	L67
push	@SP,r12
call	_getc
inc	SP,#%2
ld	r11,r2
test	r11
jr	mi	L67
ld	r2,r9
inc	r9,#%1
ld	r3,r11
ldb	@r2,rl3
ld	r2,r10
inc	r10,#%1
cp	r2,#%28
jr	gt	L6005
bitb	%6(r12),#%2
jr	eq	L66
L6005:
cp	r11,#%D
jr	ne	L66
L67:
ld	r2,r10
ld	%12(r12),r10
test	r10
jr	mi	L65
jr	eq	L65
push	@SP,r13
call	_lpxfer
inc	SP,#%2
L65:
jp	cret
end _lpoutpu
G	_lpintr	PR
~~lpintr:
E
call	csv
ld	r13,%4(FP)
~dev:=r13
dec	SP,#%4
~mp:=r12
~lp:=r11
~x:=r10
~cp:=r9
~s:=%FFF2
~e:=%FFF0
ld	r3,r13
mult	rr2,#%1A
ld	r2,r3
ld	r11,r3
add	r11,#_lpt
ldb	rl2,%6(r11)
xorb	rh2,rh2
and	r2,#%80
jr	eq	L71
ld	r12,%16(r11)
ld	r9,%14(r11)
ldb	rl2,%3(r12)
xorb	rh2,rh2
cp	r2,#%1
jr	eq	L72
ldb	rl2,%2(r12)
ld	-%10(FP),r2
ldb	rl2,%3(r12)
xorb	rh2,rh2
ld	-%E(FP),r2
incb	%18(r11),#%1
ldb	rl2,%18(r11)
xorb	rh2,rh2
cp	r2,#%A
jr	ugt	L73
push	@SP,r13
call	_lpxfer
L9007:
inc	SP,#%2
L71:
jp	cret
L73:
ldb	%13+_u,#%5
L74:
resb	%6(r11),#%7
L75:
clrb	%18(r11)
bitb	%6(r11),#%6
jr	eq	L71
resb	%6(r11),#%6
push	@SP,r11
call	_wakeup
jr	L9007
L72:
test	@r11
jr	mi	L74
jr	eq	L74
push	@SP,r13
call	_lpoutpu
inc	SP,#%2
jr	L75
end _lpintr
G	_lpxfer	PR
~~lpxfer:
E
call	csv
~dev:=%4
~mp:=r13
~lp:=r12
ld	r3,%4(FP)
mult	rr2,#%1A
ld	r12,r3
add	r12,#_lpt
ld	r13,%16(r12)
ldb	@r13,#%2
ld	r2,%4(FP)
ldb	%1(r13),rl2
clrb	%3(r13)
clr	%4(r13)
ld	r2,%14(r12)
ld	%6(r13),r2
ld	r2,%12(r12)
ld	%8(r13),r2
ldb	%2(r13),#%1
push	@SP,#%2
push	@SP,r13
call	_mapallo
inc	SP,#%4
jp	cret
end _lpxfer
G	_lpsgtty	PR
~~lpsgtty:
E
call	csv
~dev:=%4
ld	r13,%6(FP)
~v:=r13
~lp:=r12
ld	r3,%4(FP)
and	r3,#%7
mult	rr2,#%1A
ld	r2,r3
ld	r12,r3
add	r12,#_lpt
test	r13
jr	eq	L84
ldb	rl2,%6(r12)
xorb	rh2,rh2
ldb	@r13,rl2
ldb	rl2,%7(r12)
ldb	%1(r13),rl2
ld	r2,%E(r12)
ld	%2(r13),r2
ld	r2,%10(r12)
ld	%4(r13),r2
jr	L83
L84:
ldb	rl2,%9E+_u
xorb	rh2,rh2
and	r2,#%3F
set	r2,#%3
ldb	%6(r12),rl2
ldb	rl2,%9F+_u
xorb	rh2,rh2
and	r2,#%F
ldb	%7(r12),rl2
ld	r2,%A0+_u
ld	%E(r12),r2
ld	r2,%A2+_u
ld	%10(r12),r2
L83:
jp	cret
end _lpsgtty
I
end c_
