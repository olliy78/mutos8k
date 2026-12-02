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
G
_maptab	L
_maptab:
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %80
BV %0
BV %0
BV %80
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %0
BV %80
BV %80
BV %0
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %80
BV %7C
BV %0
BV %80
BV %0
BV %80
BV %80
BV %60
BV %7B
BV %FD
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %80
BV %0
BV %0
BV %80
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %0
BV %80
BV %80
BV %0
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %0
BV %80
BV %80
BV %0
BV %80
BV %0
BV %0
BV %80
BV %80
BV %0
BV %0
BV %80
BV %5C
BV %80
BV %FE
BV %0
BV %0
BV %C1
BV %C2
BV %43
BV %C4
BV %45
BV %46
BV %C7
BV %C8
BV %49
BV %4A
BV %CB
BV %4C
BV %CD
BV %CE
BV %4F
BV %D0
BV %51
BV %52
BV %D3
BV %54
BV %D5
BV %D6
BV %57
BV %58
BV %D9
BV %DA
BV %0
BV %80
BV %0
BV %0
BV %80
G
_cchars	L
_cchars:
BV %7F
BV %C0
BV %FF
BV %FF
BV %0
BV %0
BV %0
BV %0
BV %0
BV %0
BV %0
BV %0
BV %0
BV %0
BV %0
BV %80
G
_wchars	L
_wchars:
BV %0
BV %0
BV %0
BV %0
BV %80
BV %0
BV %FF
BV %3
BV %FE
BV %FF
BV %FF
BV %7
BV %FE
BV %FF
BV %FF
BV %7
G	_ttyopen	PR
~~ttyopen:
E
call	csv
~dev:=%4
ld	r13,%6(FP)
~tp:=r13
~pp:=r12
ld	r12,%1E+_u
ld	r2,%4(FP)
ld	%14(r13),r2
test	%A(r12)
jr	ne	L4
ld	%114+_u,r13
ld	r2,%4(FP)
ld	%116+_u,r2
test	%10(r13)
jr	ne	L5
ld	r2,%C(r12)
ld	%10(r13),r2
L5:
ld	r2,%10(r13)
ld	%A(r12),r2
L4:
res	%28(r13),#%1
set	%28(r13),#%2
jp	cret
end _ttyopen
G	_ttychar	PR
~~ttychars:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
ldb	%22(r13),#%3
ldb	%23(r13),#%1C
ldb	%24(r13),#%11
ldb	%25(r13),#%13
ldb	%26(r13),#%1A
ldb	%27(r13),#%FF
ldb	%18(r13),#%7F
ldb	%19(r13),#%15
clrb	%20(r13)
clrb	%21(r13)
jp	cret
end _ttychar
G	_ttyclos	PR
~~ttyclose:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
clr	%10(r13)
push	@SP,r13
call	_wflusht
inc	SP,#%2
clr	%28(r13)
clr	%2A(r13)
jp	cret
end _ttyclos
G	_ioctl	PR
~~ioctl:
E
call	csv
~fp:=r13
~ip:=r12
~uap:=r11
~dev:=r10
~fmt:=r9
ld	r11,%20+_u
push	@SP,@r11
call	_getf
inc	SP,#%2
ld	r13,r2
test	r13
jr	eq	L14
cp	%2(r11),#%6601
jr	ne	L15
ld	r2,@r11
add	r2,#%8A+_u
setb	@r2,#%0
jr	L14
L15:
cp	%2(r11),#%6602
jr	ne	L16
ld	r2,@r11
add	r2,#%8A+_u
resb	@r2,#%0
jr	L14
L16:
ld	r12,%2(r13)
ld	r9,%6(r12)
and	r9,#-%1000
cp	r9,#%2000
jr	eq	L17
cp	r9,#%3000
jr	eq	L17
ldb	%13+_u,#%19
jr	L14
L17:
ld	r10,%14(r12)
ldb	rl0,@r13
xorb	rh0,rh0
push	@SP,r0
push	@SP,%4(r11)
push	@SP,%2(r11)
push	@SP,r10
ld	r2,r10
srl	r2,#%8
ld	r3,r2
mult	rr2,#%E
ld	r2,r3
add	r2,#%8+_cdevsw
ld	r3,@r2
call	@r3
inc	SP,#%8
L14:
jp	cret
end _ioctl
G	_ttiocco	PR
~~ttioccom:
E
call	csv
~com:=%4
ld	r13,%6(FP)
~tp:=r13
~addr:=%8
~dev:=%A
dec	SP,#%2
~t:=%FFF2
~n:=r12
ld	r2,%4(FP)
ld	r3,r2
xor	r2,r2
div	rr2,#%6
ex	r2,r3
add	r3,r3
ld	r1,L6001(r3)
jp	@r1
L23:
ldb	rl2,%34(r13)
xorb	rh2,rh2
ld	-%E(FP),r2
push	@SP,#%2
push	@SP,%8(FP)
ld	r2,FP
dec	r2,#%E
push	@SP,r2
call	_copyout
inc	SP,#%6
test	r2
jr	eq	L21
L9000:
ldb	%13+_u,#%E
jr	L21
L25:
push	@SP,#%2
ld	r2,FP
dec	r2,#%E
push	@SP,r2
push	@SP,%8(FP)
call	_copyin
inc	SP,#%6
test	r2
jr	ne	L9000
ld	r0,-%E(FP)
cp	r0,_nldisp
jr	c	L27
ldb	%13+_u,#%6
L21:
ldk	r2,#%1
L20:
jp	cret
L27:
testb	%34(r13)
jr	eq	L28
push	@SP,r13
ldb	rl3,%34(r13)
xorb	rh3,rh3
mult	rr2,#%14
ld	r2,r3
add	r2,#%2+_linesw
ld	r3,@r2
call	@r3
inc	SP,#%2
L28:
test	-%E(FP)
jr	eq	L29
push	@SP,%8(FP)
push	@SP,r13
push	@SP,%A(FP)
ld	r3,-%E(FP)
mult	rr2,#%14
ld	r2,r3
add	r2,#_linesw
ld	r3,@r2
call	@r3
inc	SP,#%6
L29:
testb	%13+_u
jr	ne	L21
ld	r2,-%E(FP)
ldb	%34(r13),rl2
jr	L21
L31:
set	%28(r13),#%7
jr	L21
L32:
res	%28(r13),#%7
jr	L21
L33:
push	@SP,r13
call	_wflusht
inc	SP,#%2
L34:
push	@SP,#%6
ld	r2,r13
add	r2,#%16
push	@SP,r2
push	@SP,%8(FP)
call	_copyin
inc	SP,#%6
test	r2
jr	eq	L21
jr	L9000
L36:
push	@SP,#%6
push	@SP,%8(FP)
ld	r2,r13
add	r2,#%16
push	@SP,r2
call	_copyout
inc	SP,#%6
test	r2
jr	eq	L21
jr	L9000
L38:
push	@SP,r13
call	_wflusht
inc	SP,#%2
ldb	rl2,%21(r13)
xorb	rh2,rh2
ld	r12,r2
push	@SP,#%C
ld	r2,r13
add	r2,#%16
push	@SP,r2
push	@SP,%8(FP)
call	_copyin
inc	SP,#%6
test	r2
jp	ne	L9000
ldb	rl2,%21(r13)
xorb	rh2,rh2
and	r2,#%7F
ldb	%21(r13),rl2
ldb	rl2,%21(r13)
xorb	rh2,rh2
cp	r2,r12
jr	eq	L21
testb	%21(r13)
jr	eq	L41
set	%2A(r13),#%0
jr	L42
L41:
res	%2A(r13),#%0
L42:
clrb	%2C(r13)
jp	L21
L43:
push	@SP,#%C
push	@SP,%8(FP)
ld	r2,r13
add	r2,#%16
push	@SP,r2
call	_copyout
inc	SP,#%6
test	r2
jp	eq	L21
jp	L9000
L45:
set	%28(r13),#%9
jp	L21
L46:
clr	-%E(FP)
ld	r2,%1A(r13)
and	r2,#%22
jr	eq	L47
ld	r2,@r13
ld	-%E(FP),r2
L48:
push	@SP,#%2
push	@SP,%8(FP)
ld	r2,FP
dec	r2,#%E
push	@SP,r2
call	_copyout
inc	SP,#%6
test	r2
jp	eq	L21
jp	L9000
L47:
testb	%2E(r13)
jr	eq	L48
~cp:=r11
ld	r11,%2(r13)
L50:
ld	r2,r11
inc	r11,#%1
ldb	rl3,@r2
xorb	rh3,rh3
and	r3,#%FF
ld	r2,r3
cp	r2,#%FF
jr	eq	L48
inc	-%E(FP),#%1
jr	L50
L53:
push	@SP,r13
call	_flushtt
inc	SP,#%2
jp	L21
L55:
push	@SP,%8(FP)
push	@SP,r13
push	@SP,%4(FP)
ldb	rl3,%34(r13)
xorb	rh3,rh3
mult	rr2,#%14
ld	r2,r3
add	r2,#%8+_linesw
ld	r3,@r2
call	@r3
inc	SP,#%6
jp	L21
L56:
push	@SP,#%6
ld	r2,r13
add	r2,#%22
push	@SP,r2
push	@SP,%8(FP)
call	_copyin
inc	SP,#%6
test	r2
jp	eq	L21
jp	L9000
L58:
push	@SP,#%6
push	@SP,%8(FP)
ld	r2,r13
add	r2,#%22
push	@SP,r2
call	_copyout
inc	SP,#%6
test	r2
jp	eq	L21
jp	L9000
$DATA
$SECTION c__d
I
L6001:
WV L6003
WV L6004
WV L6005
WV L6006
WV L6007
WV L6008
$CODE
L6003:
cp	r2,#%10AC
jr	eq	L55
cp	r2,#%1357
jp	eq	L34
cp	r2,#%1358
jr	eq	L53
L60:
xor	r2,r2
jp	L20
L6004:
cp	r2,#%10AC
jr	eq	L55
cp	r2,#%1357
jp	eq	L38
cp	r2,#%1358
jr	eq	L56
jr	L60
L6005:
cp	r2,#%1355
jp	eq	L23
cp	r2,#%1357
jp	eq	L43
cp	r2,#%1358
jr	eq	L58
jr	L60
L6006:
cp	r2,#%1355
jp	eq	L25
cp	r2,#%1357
jp	eq	L31
jr	L60
L6007:
cp	r2,#%1355
jp	eq	L45
cp	r2,#%1356
jp	eq	L36
cp	r2,#%1357
jp	eq	L32
jr	L60
L6008:
cp	r2,#%1356
jp	eq	L33
cp	r2,#%1357
jp	eq	L46
jr	L60
end _ttiocco
G	_wflusht	PR
~~wflushtt:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
call	_spl5
jr	L64
L9004:
bit	%28(r13),#%4
jr	eq	L65
push	@SP,r13
ld	r2,%C(r13)
call	@r2
inc	SP,#%2
set	%28(r13),#%6
push	@SP,#%1D
ld	r2,r13
inc	r2,#%6
push	@SP,r2
call	_sleep
inc	SP,#%4
L64:
test	%6(r13)
jr	ne	L9004
L65:
push	@SP,r13
call	_flushtt
inc	SP,#%2
call	_spl0
jp	cret
end _wflusht
G	_flushtt	PR
~~flushtty:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
~s:=r12
push	@SP,r13
call	_wakeup
inc	SP,#%2
ld	r2,r13
inc	r2,#%6
push	@SP,r2
call	_wakeup
inc	SP,#%2
call	_spl6
ld	r12,r2
res	%28(r13),#%8
ld	r2,%2A(r13)
and	r2,#-%1F
ld	%2A(r13),r2
push	@SP,r13
ld	r2,%14(r13)
srl	r2,#%8
ld	r3,r2
mult	rr2,#%E
ld	r2,r3
add	r2,#%A+_cdevsw
ld	r3,@r2
call	@r3
inc	SP,#%2
L69:
ld	r2,r13
inc	r2,#%6
push	@SP,r2
call	_getc
inc	SP,#%2
test	r2
jr	pl	L69
L71:
push	@SP,r13
call	_getc
inc	SP,#%2
test	r2
jr	pl	L71
clrb	%2E(r13)
clrb	%2C(r13)
push	@SP,r12
call	_splx
inc	SP,#%2
jp	cret
end _flushtt
G	_ttyinpu	PR
~~ttyinput:
E
call	csv
ld	r13,%4(FP)
~c:=r13
ld	r12,%6(FP)
~tp:=r12
~t_flags:=r11
and	r13,#%FF
ld	r2,%1A(r12)
and	r2,#%20
jr	ne	L76
and	r13,#%7F
L76:
ld	r11,%1A(r12)
bit	r11,#%0
jr	eq	L77
push	@SP,r12
call	_ttybloc
inc	SP,#%2
L77:
ld	r2,r11
and	r2,#%20
jr	eq	L6009
ld	r2,r11
and	r2,#%22
cp	r2,#%22
jr	ne	L78
L6009:
bit	%28(r12),#%8
jr	eq	L79
ldb	rl2,%24(r12)
xorb	rh2,rh2
cp	r2,r13
jr	ne	L80
res	%28(r12),#%8
jp	L94
L80:
ldb	rl2,%25(r12)
xorb	rh2,rh2
cp	r2,r13
jp	eq	L75
res	%28(r12),#%8
push	@SP,r12
call	_ttstart
inc	SP,#%2
jr	L78
L79:
ldb	rl2,%25(r12)
xorb	rh2,rh2
cp	r2,r13
jr	ne	L82
set	%28(r12),#%8
push	@SP,r12
ld	r2,%14(r12)
srl	r2,#%8
ld	r3,r2
mult	rr2,#%E
ld	r2,r3
add	r2,#%A+_cdevsw
ld	r3,@r2
call	@r3
jp	L9005
L82:
ldb	rl2,%24(r12)
xorb	rh2,rh2
cp	r2,r13
jp	eq	L75
L78:
ld	r2,r11
and	r2,#%20
jp	ne	L96
bit	%2A(r12),#%3
jr	eq	L84
res	%2A(r12),#%3
bit	r11,#%2
jr	eq	L85
ldb	rl2,_maptab(r13)
xorb	rh2,rh2
and	r2,#%7F
jr	eq	L85
ldb	rl2,_maptab(r13)
xorb	rh2,rh2
ld	r13,r2
and	r13,#%7F
L86:
push	@SP,r12
push	@SP,r13
call	_putc
inc	SP,#%4
jp	L89
L85:
push	@SP,r12
push	@SP,r13
call	_ttyspcl
inc	SP,#%4
test	r2
jr	ne	L86
push	@SP,r12
push	@SP,#%5C
call	_putc
inc	SP,#%4
L84:
cp	r13,#%10
jr	ne	L90
testb	%21(r12)
jr	eq	L90
ld	r2,%2A(r12)
xor	r2,#%1
ld	%2A(r12),r2
ld	r2,%2A(r12)
and	r2,#%2
jp	eq	L89
L90:
bit	%2A(r12),#%1
jr	eq	L91
ld	r2,%2A(r12)
and	r2,#-%7
ld	%2A(r12),r2
cp	r13,#%D
jr	eq	L6010
cp	r13,#%A
jr	ne	L92
L6010:
ldb	rl2,%21(r12)
xorb	rh2,rh2
dec	r2,#%1
ldb	%2C(r12),rl2
jr	L93
L92:
clrb	%2C(r12)
L93:
ldb	rl2,%23(r12)
xorb	rh2,rh2
cp	r2,r13
jr	eq	L91
ldb	rl2,%22(r12)
cp	r2,r13
jp	ne	L94
L91:
ldb	rl2,%23(r12)
xorb	rh2,rh2
cp	r2,r13
jr	eq	L6012
ldb	rl2,%22(r12)
cp	r2,r13
jp	ne	L95
L6012:
push	@SP,r12
call	_flushtt
inc	SP,#%2
ldb	rl2,%22(r12)
xorb	rh2,rh2
cp	r2,r13
jr	ne	L6013
ldk	r2,#%2
jr	L6014
L6013:
ldk	r2,#%3
L6014:
ld	r13,r2
push	@SP,r13
push	@SP,%10(r12)
call	_signal
L9015:
inc	SP,#%2
ld	@SP,r12
push	@SP,#%A
L9016:
call	_ttyecho
jp	L9011
L9018:
push	@SP,r12
push	@SP,r12
call	_zapc
ld	@SP,r2
call	_ttywipe
jp	L9011
L9020:
ldb	rl2,%18(r12)
xorb	rh2,rh2
cp	r2,r13
jr	ne	L97
push	@SP,r13
push	@SP,#_cchars
call	_ttybit
inc	SP,#%4
test	r2
jr	ne	L9018
push	@SP,r12
call	_zapc
jp	L9007
L97:
ldb	rl2,%19(r12)
xorb	rh2,rh2
cp	r2,r13
jr	ne	L101
ld	r2,r11
and	r2,#%100
jr	eq	L103
push	@SP,r13
push	@SP,#_cchars
call	_ttybit
inc	SP,#%4
test	r2
jr	ne	L106
L103:
push	@SP,r12
call	_zapc
inc	SP,#%2
test	r2
jr	pl	L103
push	@SP,r12
push	@SP,r13
call	_ttyecho
jr	L9015
L106:
push	@SP,r12
call	_zapc
inc	SP,#%2
ld	r13,r2
test	r13
jp	mi	L94
ldb	rl2,%2D(r12)
xorb	rh2,rh2
and	r2,#%FF
jr	mi	L106
jr	eq	L106
push	@SP,r12
push	@SP,r13
call	_ttywipe
inc	SP,#%4
jr	L106
L101:
ldb	rl2,%26(r12)
xorb	rh2,rh2
cp	r2,r13
jr	ne	L110
push	@SP,r12
push	@SP,#%A
call	_ttyecho
jr	L9008
L110:
cp	r13,#%5C
jr	ne	L113
set	%2A(r12),#%3
push	@SP,r12
push	@SP,r13
jr	L9016
L113:
cp	r13,#%12
jr	ne	L115
test	%6(r12)
jp	ne	L94
push	@SP,r12
push	@SP,#%A
call	_ttyecho
inc	SP,#%2
ld	@SP,#%1
push	@SP,r12
call	_ttyrety
jr	L9011
L115:
cp	r13,#%17
jr	ne	L96
push	@SP,r12
push	@SP,r12
call	_zapc
inc	SP,#%2
ld	r13,r2
push	@SP,r13
call	_ttywipe
inc	SP,#%2
ld	@SP,r13
push	@SP,#_wchars
call	_ttybit
inc	SP,#%4
test	r2
jr	eq	L94
jr	L119
L9010:
push	@SP,r12
push	@SP,r13
call	_ttywipe
inc	SP,#%4
L119:
push	@SP,r12
call	_zapc
inc	SP,#%2
ld	r13,r2
push	@SP,r13
push	@SP,#_wchars
call	_ttybit
inc	SP,#%4
test	r2
jr	ne	L9010
test	r13
jr	mi	L94
push	@SP,r12
push	@SP,r13
call	_putc
L9011:
inc	SP,#%4
jr	L94
L95:
bit	r11,#%1
jp	eq	L9020
L96:
cp	r13,#%D
jr	ne	L122
bit	r11,#%4
jr	eq	L122
ldk	r13,#%A
L122:
bit	r11,#%2
jr	eq	L123
cp	r13,#%41
jr	lt	L123
cp	r13,#%5A
jr	gt	L123
add	r13,#%20
L123:
cp	@r12,#%100
jr	le	L124
push	@SP,r12
call	_flushtt
jr	L9005
L124:
push	@SP,r12
push	@SP,r13
call	_putc
L9008:
inc	SP,#%4
ld	r2,r11
and	r2,#%22
jr	ne	L6016
cp	r13,#%A
jr	eq	L6016
ldb	rl2,%26(r12)
xorb	rh2,rh2
cp	r2,r13
jr	eq	L6016
ldb	rl2,%27(r12)
cp	r2,r13
jr	ne	L89
L6016:
ld	r2,r11
and	r2,#%22
jr	ne	L126
push	@SP,r12
push	@SP,#%FF
call	_putc
inc	SP,#%4
test	r2
jr	ne	L126
incb	%2E(r12),#%1
L126:
push	@SP,r12
call	_wakeup
L9007:
inc	SP,#%2
L89:
push	@SP,r12
push	@SP,r13
call	_ttyecho
inc	SP,#%4
test	r2
jr	eq	L75
L94:
push	@SP,r12
call	_ttstart
L9005:
inc	SP,#%2
L75:
jp	cret
end _ttyinpu
G	_ttyrety	PR
~~ttyretyp:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
~flag:=%6
~cp:=r12
~c:=r11
~n:=r10
~width:=r9
~col:=r8
ld	r12,%2(r13)
ldb	rl2,%2E(r13)
xorb	rh2,rh2
ld	r10,r2
testb	%20(r13)
jr	eq	L6018
ldb	rl2,%20(r13)
and	r2,#%FF
jr	L6019
L6018:
ld	r2,#%FF
L6019:
ld	r9,r2
xor	r8,r8
ld	r11,@r13
jr	L130
L9022:
test	r10
jr	eq	L132
ld	r2,r12
inc	r12,#%1
ldb	rl3,@r2
xorb	rh3,rh3
and	r3,#%FF
ld	r2,r3
cp	r2,#%FF
jr	ne	L134
dec	r10,#%1
jr	L134
L132:
bit	%1A(r13),#%2
jr	eq	L6021
ldb	rl2,@r12
xorb	rh2,rh2
cp	r2,#%41
jr	c	L6021
cp	r2,#%5A
jr	ule	L6020
L6021:
push	@SP,r13
ldb	rl0,@r12
xorb	rh0,rh0
push	@SP,r0
call	_ttyspcl
inc	SP,#%4
test	r2
jr	eq	L135
L6020:
test	%6(FP)
jr	eq	L136
push	@SP,r13
push	@SP,#%5C
call	_ttyecho
inc	SP,#%4
jr	L135
L136:
inc	r8,#%1
L135:
test	%6(FP)
jr	eq	L138
push	@SP,r13
ld	r2,r12
inc	r12,#%1
ldb	rl0,@r2
xorb	rh0,rh0
push	@SP,r0
call	_ttyecho
inc	SP,#%4
jr	L134
L138:
ld	r2,r12
inc	r12,#%1
ldb	rl3,@r2
xorb	rh3,rh3
cp	r3,#%9
jr	ne	L140
ld	r2,r8
ldk	r3,#%8
ld	r4,r8
and	r4,#%7
sub	r3,r4
add	r2,r3
ld	r8,r2
jr	L141
L140:
inc	r8,#%1
L141:
cp	r8,r9
jr	lt	L134
sub	r8,r9
L134:
ld	r2,r12
and	r2,#%F
jr	ne	L130
ld	r12,-%10(r12)
inc	r12,#%2
L130:
ld	r2,r11
dec	r11,#%1
test	r2
jr	ne	L9022
ld	r2,r8
jp	cret
end _ttyrety
G	_ttyecho	PR
~~ttyecho:
E
call	csv
ld	r13,%4(FP)
~c:=r13
ld	r12,%6(FP)
~tp:=r12
and	r13,#%7F
ld	r2,%1A(r12)
and	r2,#%8
jr	eq	L6023
push	@SP,r13
push	@SP,#_cchars
call	_ttybit
inc	SP,#%4
test	r2
jr	eq	L147
ld	r2,%1A(r12)
and	r2,#%200
jr	ne	L147
L6023:
xor	r2,r2
L146:
jp	cret
L147:
bit	%2A(r12),#%4
jr	eq	L148
res	%2A(r12),#%4
push	@SP,r12
push	@SP,#%5D
call	_ttyoutp
inc	SP,#%4
L148:
bit	%1A(r12),#%2
jr	eq	L149
cp	r13,#%41
jr	lt	L149
cp	r13,#%5A
jr	gt	L149
add	r13,#%20
L149:
cp	r13,#%A
jr	ne	L150
bit	%2A(r12),#%0
jr	eq	L150
ld	r2,%1A(r12)
and	r2,#%20
jr	ne	L150
testb	%2C(r12)
jr	eq	L150
decb	%2C(r12),#%1
L150:
push	@SP,r12
push	@SP,r13
call	_ttyoutp
inc	SP,#%4
ldk	r2,#%1
jr	L146
end _ttyecho
G	_ttywipe	PR
~~ttywipe:
E
call	csv
ld	r13,%4(FP)
~c:=r13
ld	r12,%6(FP)
~tp:=r12
ld	r2,%1A(r12)
and	r2,#%8
jp	eq	L154
test	r13
jr	pl	L155
push	@SP,r12
push	@SP,#%7
jp	L9024
L155:
bit	%1A(r12),#%8
jp	eq	L156
ldk	r11,#%1
~n:=r11
push	@SP,r13
push	@SP,#_cchars
call	_ttybit
inc	SP,#%4
test	r2
jr	eq	L157
xor	r11,r11
bit	%1A(r12),#%9
jr	eq	L158
ldk	r11,#%2
L158:
push	@SP,r12
push	@SP,r13
call	_ttyspcl
inc	SP,#%4
test	r2
jr	eq	L160
jr	L6026
L157:
cp	r13,#%9
jr	ne	L161
push	@SP,#%0
push	@SP,r12
call	_ttyrety
inc	SP,#%4
ld	r11,r2
test	r2
jr	eq	L162
ldb	rl2,%2D(r12)
xorb	rh2,rh2
and	r2,#%FF
ldb	rl3,%1E(r12)
xorb	rh3,rh3
and	r3,#%FF
cp	r3,r11
jr	pl	L6024
ld	r3,r11
jr	L6025
L6024:
ldb	rl3,%1E(r12)
xorb	rh3,rh3
and	r3,#%FF
L6025:
sub	r2,r3
ld	r11,r2
jr	L163
L162:
ldb	rl2,%2D(r12)
xorb	rh2,rh2
and	r2,#%FF
ldb	rl3,%1E(r12)
xorb	rh3,rh3
and	r3,#%FF
sub	r2,r3
ld	r11,r2
jr	ne	L163
ldk	r11,#%8
L163:
ldb	rl2,%1E(r12)
xorb	rh2,rh2
and	r2,#%FF
ldb	rl3,%2D(r12)
xorb	rh3,rh3
and	r3,#%FF
sub	r3,r11
cp	r2,r3
jr	mi	L160
clrb	%1E(r12)
jr	L160
L161:
bit	%1A(r12),#%2
jr	eq	L160
cp	r13,#%41
jr	lt	L6027
cp	r13,#%5A
jr	le	L6026
L6027:
cp	r13,#%60
jr	eq	L6026
cp	r13,#%7B
jr	lt	L160
L6026:
inc	r11,#%1
L160:
test	r11
jr	mi	L6028
ldb	rl2,%2D(r12)
xorb	rh2,rh2
and	r2,#%FF
cp	r2,r11
jr	pl	L171
L6028:
push	@SP,r12
push	@SP,#%A
call	_ttyoutp
inc	SP,#%2
ld	@SP,#%1
push	@SP,r12
call	_ttyrety
jr	L9023
L171:
ld	r2,r11
dec	r11,#%1
test	r2
jr	eq	L154
push	@SP,r12
push	@SP,#%8
call	_ttyoutp
inc	SP,#%2
ld	@SP,r12
push	@SP,#%20
call	_ttyoutp
inc	SP,#%2
ld	@SP,r12
push	@SP,#%8
call	_ttyoutp
inc	SP,#%4
jr	L171
L156:
ld	r2,%2A(r12)
and	r2,#%10
jr	ne	L173
set	%2A(r12),#%4
push	@SP,r12
push	@SP,#%5B
call	_ttyoutp
inc	SP,#%4
L173:
push	@SP,r12
push	@SP,r13
L9024:
call	_ttyoutp
L9023:
inc	SP,#%4
L154:
jp	cret
end _ttywipe
G	_zapc	PR
~~zapc:
E
call	csv
ld	r13,%4(FP)
~q:=r13
~bp:=r12
~cp:=r11
~c:=r10
~s:=r9
call	_spl6
ld	r9,r2
ld	r11,%4(r13)
test	r11
jr	eq	L6029
dec	r11,#%1
ld	r2,r11
ldb	rl3,@r2
xorb	rh3,rh3
ld	r10,r3
and	r10,#%FF
cp	r10,#%FF
jr	ne	L177
L6029:
push	@SP,r9
call	_splx
inc	SP,#%2
ld	r2,#-%1
L176:
jp	cret
L177:
ld	%4(r13),r11
dec	r11,#%2
dec	@r13,#%1
test	@r13
jr	eq	L6030
jr	pl	L178
L6030:
ld	r12,r11
and	r12,#-%10
xor	r2,r2
ld	%4(r13),r2
ld	%2(r13),r2
ld	r2,_cfreeli
ld	@r12,r2
ld	_cfreeli,r12
jr	L179
L178:
ld	r2,r11
and	r2,#%F
jr	ne	L179
ld	r12,r11
ld	r2,_cfreeli
ld	@r12,r2
ld	_cfreeli,r12
ld	r12,%2(r13)
and	r12,#-%10
jr	L181
L9026:
ld	r12,@r12
L181:
ld	r0,@r12
cp	r0,r11
jr	ne	L9026
clr	@r12
ld	r2,r12
inc	r2,#%10
ld	%4(r13),r2
L179:
push	@SP,r9
call	_splx
inc	SP,#%2
ld	r2,r10
jr	L176
end _zapc
G	_ttybit	PR
~~ttybit:
E
call	csv
~area:=%4
ld	r13,%6(FP)
~bit:=r13
test	r13
jr	pl	L6031
xor	r2,r2
L185:
jp	cret
L6031:
ld	r2,r13
sra	r2,#%3
add	r2,%4(FP)
ldk	r3,#%1
ld	r4,r13
and	r4,#%7
sda	r3,r4
ldb	rl4,@r2
xorb	rh4,rh4
and	r3,r4
ld	r2,r3
jr	L185
end _ttybit
G	_ttyspcl	PR
~~ttyspcl:
E
call	csv
ld	r13,%4(FP)
~c:=r13
ld	r12,%6(FP)
~tp:=r12
~cp:=r11
~n:=r10
test	r13
jr	pl	L189
L9033:
xor	r2,r2
jr	L188
L189:
ld	r11,r12
add	r11,#%22
xor	r10,r10
jr	L190
L9030:
ld	r2,r11
inc	r11,#%1
ldb	rl3,@r2
xorb	rh3,rh3
cp	r3,r13
jr	eq	L9028
inc	r10,#%1
L190:
cp	r10,#%6
jr	c	L9030
ldb	rl2,%18(r12)
xorb	rh2,rh2
cp	r2,r13
jr	eq	L9028
ldb	rl2,%19(r12)
cp	r2,r13
jr	ne	L194
jr	L9028
L9032:
testb	%21(r12)
jr	eq	L9033
L9028:
ldk	r2,#%1
L188:
jp	cret
L194:
cp	r13,#%12
jr	eq	L9028
cp	r13,#%17
jr	eq	L9028
cp	r13,#%10
jr	eq	L9032
jr	L9033
end _ttyspcl
G	_ttybloc	PR
~~ttyblock:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
~x:=r12
ld	r12,@r13
cp	r12,#%100
jr	le	L199
push	@SP,r13
call	_flushtt
inc	SP,#%2
res	%28(r13),#%A
L199:
cp	r12,#%80
jr	lt	L198
ld	r2,%28(r13)
and	r2,#%400
jr	ne	L198
ld	r2,r13
inc	r2,#%6
push	@SP,r2
ldb	rl0,%25(r13)
xorb	rh0,rh0
push	@SP,r0
call	_putc
inc	SP,#%4
test	r2
jr	ne	L198
set	%28(r13),#%A
push	@SP,r13
call	_ttstart
inc	SP,#%2
L198:
jp	cret
end _ttybloc
G	_ttyoutp	PR
~~ttyoutpu:
E
call	csv
ld	r13,%4(FP)
~c:=r13
ld	r12,%6(FP)
~tp:=r12
~colp:=r11
cp	r13,#%A
jr	ne	L205
bit	%1A(r12),#%4
jr	eq	L205
push	@SP,r12
push	@SP,#%D
call	_ttyoutp
inc	SP,#%4
L205:
ld	r2,%1A(r12)
and	r2,#%20
jr	ne	L206
and	r13,#%7F
bit	%1A(r12),#%9
jr	eq	L207
push	@SP,r13
push	@SP,#_cchars
call	_ttybit
inc	SP,#%4
test	r2
jr	eq	L207
push	@SP,r12
push	@SP,#%5E
call	_ttyoutp
inc	SP,#%4
cp	r13,#%7F
jr	ne	L208
ld	r13,#%23
jr	L207
L208:
or	r13,#%60
L207:
testb	%21(r12)
jr	eq	L206
bit	%2A(r12),#%0
jr	eq	L206
cp	r13,#%A
jr	ne	L6036
incb	%2C(r12),#%1
ldb	rl2,%2C(r12)
xorb	rh2,rh2
and	r2,#%FF
ldb	rl3,%21(r12)
xorb	rh3,rh3
and	r3,#%FF
cp	r2,r3
jr	pl	L6035
L6036:
cp	r13,#%C
jr	ne	L206
L6035:
clrb	%2C(r12)
set	%2A(r12),#%2
ld	r2,r12
inc	r2,#%6
push	@SP,r2
push	@SP,#%80
call	_putc
inc	SP,#%4
L206:
bit	%1A(r12),#%2
jr	eq	L212
cp	r13,#%61
jr	lt	L213
cp	r13,#%7A
jr	gt	L213
add	r13,#-%20
jr	L212
L9035:
bit	%1A(r12),#%A
jr	eq	L221
testb	%1E(r12)
jr	ne	L225
ldb	rl2,%2D(r12)
xorb	rh2,rh2
ldb	%1E(r12),rl2
L225:
push	@SP,r12
push	@SP,#%20
call	_ttyoutp
inc	SP,#%4
ldb	rl2,@r11
xorb	rh2,rh2
and	r2,#%7
jr	ne	L225
jp	L204
L213:
cp	r13,#%41
jr	lt	L215
cp	r13,#%5A
jr	gt	L215
push	@SP,r12
push	@SP,#%5C
call	_ttyoutp
inc	SP,#%4
jr	L212
L215:
ld	r11,#L217
L218:
ld	r2,r11
inc	r11,#%1
ldb	rl3,@r2
xorb	rh3,rh3
testb	rl3
jr	eq	L212
ld	r2,r11
inc	r11,#%1
ldb	rl3,@r2
xorb	rh3,rh3
cp	r3,r13
jr	ne	L218
push	@SP,r12
push	@SP,#%5C
call	_ttyoutp
inc	SP,#%4
ldb	rl2,-%2(r11)
xorb	rh2,rh2
ld	r13,r2
L212:
ld	r11,r12
add	r11,#%2D
cp	r13,#%9
jr	eq	L9035
L221:
cp	r13,#%20
jr	lt	L226
cp	r13,#%7E
jr	gt	L226
testb	%20(r12)
jr	eq	L227
ldb	rl2,@r11
xorb	rh2,rh2
and	r2,#%FF
ldb	rl3,%20(r12)
xorb	rh3,rh3
and	r3,#%FF
cp	r2,r3
jr	mi	L227
push	@SP,r12
push	@SP,#%A
call	_ttyoutp
inc	SP,#%4
L227:
incb	@r11,#%1
ld	r2,r12
inc	r2,#%6
push	@SP,r2
push	@SP,r13
jr	L9037
L226:
ld	r2,r12
inc	r2,#%6
push	@SP,r2
push	@SP,r13
call	_putc
inc	SP,#%4
ld	r2,r13
and	r2,#%7F
sub	r2,#%8
cp	r2,#%5
jr	ugt	L204
add	r2,r2
ld	r1,L6038(r2)
jp	@r1
L230:
testb	@r11
jr	eq	L204
decb	@r11,#%1
jr	L204
L233:
ldb	rl2,@r11
xorb	rh2,rh2
or	r2,#%7
ldb	@r11,rl2
incb	@r11,#%1
ldb	rl2,%1E(r12)
L9039:
xorb	rh2,rh2
ld	r13,r2
jr	L228
L234:
bit	%1A(r12),#%A
jr	eq	L235
clrb	%1E(r12)
L235:
clrb	@r11
ldb	rl2,%1C(r12)
jr	L9039
L237:
ldb	rl2,%1F(r12)
jr	L9039
L238:
clrb	@r11
ldb	rl2,%1D(r12)
jr	L9039
$DATA
$SECTION c__d
I
L6038:
WV L230
WV L233
WV L234
WV L237
WV L237
WV L238
$CODE
L228:
test	r13
jr	eq	L204
ld	r2,%1A(r12)
and	r2,#%20
jr	ne	L204
ld	r2,r12
inc	r2,#%6
push	@SP,r2
ld	r2,r13
set	r2,#%7
push	@SP,r2
L9037:
call	_putc
inc	SP,#%4
L204:
jp	cret
end _ttyoutp
G	_ttrstrt	PR
~~ttrstrt:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
res	%28(r13),#%0
push	@SP,r13
call	_ttstart
inc	SP,#%2
jp	cret
end _ttrstrt
G	_ttstart	PR
~~ttstart:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
~s:=r12
call	_spl5
ld	r12,r2
ld	r2,%28(r13)
and	r2,#%121
jr	ne	L246
push	@SP,r13
ld	r2,%C(r13)
call	@r2
inc	SP,#%2
L246:
push	@SP,r12
call	_splx
inc	SP,#%2
jp	cret
end _ttstart
G	_ttread	PR
~~ttread:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
~c:=r12
ld	r2,%28(r13)
and	r2,#%10
jr	ne	L250
xor	r2,r2
jr	L249
L250:
call	_spl5
jr	L251
L9043:
test	@r13
jr	ne	L252
L6039:
ld	r2,%28(r13)
and	r2,#%10
jr	eq	L9045
push	@SP,#%1C
push	@SP,r13
call	_sleep
inc	SP,#%4
L251:
ld	r2,%1A(r13)
and	r2,#%22
jr	ne	L6040
testb	%2E(r13)
jr	eq	L6039
L6040:
ld	r2,%1A(r13)
and	r2,#%22
jr	ne	L9043
L252:
call	_spl0
ld	r2,%1A(r13)
and	r2,#%22
jr	eq	L258
L255:
test	@r13
jr	eq	L257
push	@SP,r13
call	_getc
ld	@SP,r2
call	_passc
inc	SP,#%2
test	r2
jr	mi	L257
jr	L255
L258:
push	@SP,r13
call	_getc
inc	SP,#%2
ld	r12,r2
cp	r12,#%FF
jr	eq	L259
push	@SP,r12
call	_passc
inc	SP,#%2
test	r2
jr	pl	L258
L259:
cp	r12,#%FF
jr	eq	L260
ld	r2,%2(r13)
ldb	rl3,@r2
xorb	rh3,rh3
and	r3,#%FF
ld	r2,r3
cp	r2,#%FF
jr	ne	L260
push	@SP,r13
call	_getc
inc	SP,#%2
ld	r12,r2
L260:
cp	r12,#%FF
jr	ne	L261
decb	%2E(r13),#%1
L261:
testb	%21(r13)
jr	eq	L262
set	%2A(r13),#%0
ld	r2,%2A(r13)
and	r2,#-%7
ld	%2A(r13),r2
clrb	%2C(r13)
jr	L257
L262:
res	%2A(r13),#%0
L257:
bit	%28(r13),#%A
jr	eq	L9045
cp	@r13,#%33
jr	ge	L9045
ld	r2,r13
inc	r2,#%6
push	@SP,r2
ldb	rl0,%24(r13)
xorb	rh0,rh0
push	@SP,r0
call	_putc
inc	SP,#%4
test	r2
jr	ne	L9045
res	%28(r13),#%A
push	@SP,r13
call	_ttstart
inc	SP,#%2
L9045:
ld	r2,@r13
L249:
jp	cret
end _ttread
G	_ttwrite	PR
~~ttwrite:
E
call	csv
ld	r13,%4(FP)
~tp:=r13
~c:=r12
ld	r2,%28(r13)
and	r2,#%10
jr	ne	L270
L9049:
xor	r2,r2
jp	cret
L6041:
push	@SP,r13
call	_ttstart
inc	SP,#%2
set	%28(r13),#%6
push	@SP,#%1D
ld	r2,r13
inc	r2,#%6
push	@SP,r2
call	_sleep
inc	SP,#%4
jr	L272
L9048:
push	@SP,r13
push	@SP,r12
call	_ttyoutp
inc	SP,#%4
L270:
test	%28+_u
jr	eq	L271
call	_spl5
L272:
cp	%6(r13),#%64
jr	gt	L6041
bit	%2A(r13),#%2
jr	ne	L6041
call	_spl0
call	_cpass
ld	r12,r2
test	r12
jr	pl	L9048
L271:
push	@SP,r13
call	_ttstart
inc	SP,#%2
jr	L9049
end _ttwrite
I
L217:
BV %28;BV %7B;BV %29;BV %7D;BV %21;BV %7C;BV %5E;BV %7E;BV %27;BV %60;BV %0
end c_
