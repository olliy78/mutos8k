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
G	_exece	PR
~~exece:
E
call	csv
dec	SP,#%10
~nc:=r13
~cp:=r12
~bp:=r11
~uap:=r10
~na:=%FFF2
~ne:=%FFF0
~ns:=%FFEE
~bno:=%FFEC
~ucp:=%FFEA
~ap:=%FFE8
~c:=%FFE6
~ip:=%FFE4
push	@SP,#%0
push	@SP,#_uchar
call	_namei
inc	SP,#%4
ld	-%1C(FP),r2
test	r2
jp	eq	L3
push	@SP,#%40
push	@SP,-%1C(FP)
call	_access
inc	SP,#%4
test	r2
jr	ne	L6000
ld	r2,-%1C(FP)
inc	r2,#%6
ld	r3,@r2
and	r3,#-%1000
ld	r2,r3
cp	r2,#-%8000
jr	ne	L6000
ld	r2,-%1C(FP)
inc	r2,#%6
ld	r3,@r2
and	r3,#%49
jr	ne	L4
L6000:
ldb	%13+_u,#%D
jp	L9002
L4:
clr	-%14(FP)
xor	r11,r11
clr	-%E(FP)
clr	-%10(FP)
xor	r13,r13
ld	r10,%20+_u
push	@SP,#%A
push	@SP,#_swapmap
call	_malloc
inc	SP,#%4
ld	-%14(FP),r2
test	r2
jr	ne	L5
push	@SP,#L6
call	_panic
inc	SP,#%2
L5:
test	%2(r10)
jr	eq	L7
L8:
clr	-%18(FP)
test	%2(r10)
jr	eq	L10
push	@SP,%2(r10)
call	_fuword
inc	SP,#%2
ld	-%18(FP),r2
inc	%2(r10),#%2
L10:
test	-%18(FP)
jr	ne	L11
test	%4(r10)
jr	eq	L11
clr	%2(r10)
push	@SP,%4(r10)
call	_fuword
inc	SP,#%2
ld	-%18(FP),r2
test	r2
jr	eq	L7
inc	%4(r10),#%2
inc	-%10(FP),#%1
L11:
test	-%18(FP)
jr	eq	L7
inc	-%E(FP),#%1
ld	r0,-%18(FP)
cp	r0,#-%1
jr	ne	L15
ldb	%13+_u,#%E
L15:
cp	r13,#%13FF
jr	lt	L16
ldb	%13+_u,#%7
L16:
ld	r2,-%18(FP)
inc	-%18(FP),#%1
push	@SP,r2
call	_fubyte
inc	SP,#%2
ld	-%1A(FP),r2
test	r2
jr	pl	L17
ldb	%13+_u,#%E
L17:
testb	%13+_u
jp	ne	L18
ld	r2,r13
and	r2,#%1FF
jr	ne	L19
test	r11
jr	eq	L20
push	@SP,r11
call	_bdwrite
inc	SP,#%2
L20:
ld	r3,-%14(FP)
exts	rr2
ld	r5,r13
sra	r5,#%9
exts	rr4
addl	rr2,rr4
addl	rr2,_swplo
pushl	@SP,rr2
push	@SP,_swapdev
call	_getblk
inc	SP,#%6
ld	r11,r2
ld	r12,%E(r11)
L19:
inc	r13,#%1
ld	r2,r12
inc	r12,#%1
ld	r3,-%1A(FP)
ldb	@r2,rl3
test	-%1A(FP)
jr	eq	L8
jr	pl	L15
jr	L8
L7:
test	r11
jr	eq	L21
push	@SP,r11
call	_bdwrite
inc	SP,#%2
L21:
xor	r11,r11
inc	r13,#%1
res	r13,#%0
ld	r2,-%E(FP)
inc	r2,#%3
sla	r2,#%1
ld	-%12(FP),r2
push	@SP,r2
push	@SP,r13
push	@SP,-%1C(FP)
call	_getxfil
inc	SP,#%6
test	r2
jr	ne	L18
testb	%13+_u
jr	ne	L18
ld	r2,r13
neg	r2
dec	r2,#%2
ld	-%16(FP),r2
sub	r2,-%12(FP)
ld	-%18(FP),r2
ld	r2,%104+_u
inc	r2,#%10
ld	r3,-%18(FP)
ld	@r2,r3
ld	r2,-%E(FP)
sub	r2,-%10(FP)
push	@SP,r2
push	@SP,-%18(FP)
call	_suword
inc	SP,#%4
xor	r13,r13
jr	L22
L9004:
push	@SP,-%16(FP)
push	@SP,-%18(FP)
call	_suword
inc	SP,#%4
L27:
ld	r2,r13
and	r2,#%1FF
jr	ne	L28
test	r11
jr	eq	L29
push	@SP,r11
call	_brelse
inc	SP,#%2
L29:
ld	r3,-%14(FP)
exts	rr2
ld	r5,r13
sra	r5,#%9
exts	rr4
addl	rr2,rr4
addl	rr2,_swplo
pushl	@SP,rr2
push	@SP,_swapdev
call	_bread
inc	SP,#%6
ld	r11,r2
set	@r11,#%7
res	@r11,#%9
ld	r12,%E(r11)
L28:
ld	r2,r12
inc	r12,#%1
ldb	rl3,@r2
xorb	rh3,rh3
ld	-%1A(FP),r3
push	@SP,r3
ld	r2,-%16(FP)
inc	-%16(FP),#%1
push	@SP,r2
call	_subyte
inc	SP,#%4
inc	r13,#%1
ld	r2,-%1A(FP)
and	r2,#%FF
jr	ne	L27
L22:
inc	-%18(FP),#%2
ld	r0,-%E(FP)
cp	r0,-%10(FP)
jr	ne	L24
push	@SP,#%0
push	@SP,-%18(FP)
call	_suword
inc	SP,#%4
inc	-%18(FP),#%2
L24:
dec	-%E(FP),#%1
jr	pl	L9004
push	@SP,#%0
push	@SP,-%18(FP)
call	_suword
inc	SP,#%2
ld	@SP,#%0
push	@SP,-%16(FP)
call	_suword
inc	SP,#%4
call	_setregs
L18:
test	r11
jr	eq	L30
push	@SP,r11
call	_brelse
inc	SP,#%2
L30:
testb	%13+_u
jr	eq	L31
xor	r13,r13
jr	L32
L9006:
ld	r3,-%14(FP)
exts	rr2
ld	r1,r13
exts	rr0
addl	rr2,rr0
addl	rr2,_swplo
pushl	@SP,rr2
push	@SP,_swapdev
call	_getblk
inc	SP,#%6
ld	r11,r2
set	@r11,#%7
res	@r11,#%9
push	@SP,r11
call	_brelse
inc	SP,#%2
inc	r13,#%1
L32:
cp	r13,#%A
jr	lt	L9006
L31:
push	@SP,-%14(FP)
push	@SP,#%A
push	@SP,#_swapmap
call	_mfree
inc	SP,#%6
L9002:
push	@SP,-%1C(FP)
call	_iput
inc	SP,#%2
L3:
jp	cret
end _exece
G	_getxfil	PR
~~getxfile:
E
call	csv
ld	r13,%4(FP)
~ip:=r13
~nargc:=%6
~ns:=%8
dec	SP,#%6
~ds:=r12
~sep:=r11
~ts:=r10
~ss:=r9
~i:=r8
~overlay:=%FFF2
~lsize:=%FFEE
ld	r2,#%118+_u
ld	%26+_u,r2
ld	%28+_u,#%2
xor	r0,r0
ld	r1,r0
ldl	%2A+_u,rr0
ldb	%12+_u,#%1
push	@SP,r13
call	_readi
inc	SP,#%2
testb	%13+_u
jp	ne	L38
bit	%118+_u,#%8
jr	eq	L39
ld	%28+_u,#%28
jr	L40
L39:
ld	%28+_u,#%10
L40:
xor	r0,r0
ld	r1,r0
ldl	%2A+_u,rr0
ldb	%12+_u,#%1
ld	r2,#%118+_u
ld	%26+_u,r2
push	@SP,r13
call	_readi
inc	SP,#%2
clrb	%12+_u
testb	%13+_u
jp	ne	L38
test	%28+_u
jr	eq	L41
L9013:
ldb	%13+_u,#%8
jp	L38
L41:
xor	r11,r11
clr	-%E(FP)
ld	r0,%118+_u
cp	r0,#-%17F9
jr	ne	L42
ld	r3,%11C+_u
xor	r2,r2
ld	r5,%11A+_u
xor	r4,r4
addl	rr2,rr4
ldl	-%12(FP),rr2
ld	r2,-%10(FP)
ld	%11C+_u,r2
ldl	rr2,-%12(FP)
ld	r5,%11C+_u
cpl	rr2,rr4
jr	eq	L43
L9014:
ldb	%13+_u,#%C
jp	L38
L43:
clr	%11A+_u
jr	L44
L9019:
ldb	rl2,@r13
xorb	rh2,rh2
and	r2,#%20
jr	ne	L49
ldb	rl2,%1(r13)
xorb	rh2,rh2
cp	r2,#%1
jr	eq	L49
L9015:
ldb	%13+_u,#%1A
jp	L38
L42:
ld	r0,%118+_u
cp	r0,#-%18F9
jr	ne	L9013
ld	r3,%136+_u
xor	r2,r2
ld	r5,%134+_u
xor	r4,r4
addl	rr2,rr4
ldl	-%12(FP),rr2
ld	r2,-%10(FP)
ld	%136+_u,r2
ldl	rr2,-%12(FP)
ld	r5,%136+_u
cpl	rr2,rr4
jr	ne	L9014
clr	%134+_u
L44:
bit	%118+_u,#%8
jr	eq	L48
test	%134+_u
jr	ne	L9019
L49:
test	%11A+_u
jr	eq	L48
ldb	rl2,@r13
xorb	rh2,rh2
and	r2,#%20
jr	ne	L48
ldb	rl2,%1(r13)
xorb	rh2,rh2
cp	r2,#%1
jr	ne	L9015
L48:
bit	%118+_u,#%8
jr	eq	L51
ld	r10,%134+_u
add	r10,#%FF
srl	r10,#%8
ld	r3,%136+_u
xor	r2,r2
ld	r5,%138+_u
jr	L9009
L51:
ld	r10,%11A+_u
add	r10,#%FF
srl	r10,#%8
ld	r3,%11C+_u
xor	r2,r2
ld	r5,%11E+_u
L9009:
xor	r4,r4
addl	rr2,rr4
ldl	-%12(FP),rr2
ld	r5,-%10(FP)
cpl	rr2,rr4
jr	ne	L9014
ld	r12,r5
add	r12,#%FF
srl	r12,#%8
ld	r9,%6(FP)
add	r9,%8(FP)
add	r9,#%FF
srl	r9,#%8
inc	r9,#%5
test	-%E(FP)
jr	eq	L54
testb	%113+_u
jr	ne	L6003
ld	r2,r10
add	r2,#%FF
ld	r3,#-%8
sdl	r2,r3
ld	r3,%A8+_u
add	r3,#%FF
ld	r4,#-%8
sdl	r3,r4
cp	r2,r3
jp	ne	L9014
L6003:
test	%6(FP)
jp	ne	L9014
ld	r12,%AA+_u
ld	r9,%AC+_u
ldb	rl2,%113+_u
xorb	rh2,rh2
ld	r11,r2
call	_xfree
push	@SP,r13
call	_xalloc
inc	SP,#%2
bit	%118+_u,#%8
jr	eq	L56
ld	r2,%104+_u
add	r2,#%18
ld	r3,%128+_u
L9017:
res	r3,#%0
ld	@r2,r3
jr	L58
L56:
ld	r2,%104+_u
add	r2,#%18
ld	r3,%122+_u
jr	L9017
L54:
push	@SP,#%2
push	@SP,r11
push	@SP,r9
push	@SP,r12
push	@SP,r10
call	_estabur
inc	SP,#%A
test	r2
jr	ne	L38
clr	%110+_u
call	_xfree
ld	r8,#%100
jr	L59
L9011:
ld	r2,%1E+_u
inc	r2,#%10
ld	r3,@r2
add	r3,r8
push	@SP,r3
call	_clearse
inc	SP,#%2
L59:
dec	r8,#%1
jr	pl	L9011
push	@SP,r13
call	_xalloc
ld	@SP,#%2
push	@SP,#%0
push	@SP,#%0
push	@SP,r12
push	@SP,#%0
call	_estabur
inc	SP,#%A
clr	%26+_u
bit	%118+_u,#%8
jr	eq	L61
ld	r3,%134+_u
add	r3,#%28
xor	r2,r2
ldl	%2A+_u,rr2
ld	r2,%136+_u
jr	L9012
L61:
ld	r3,%11A+_u
inc	r3,#%10
xor	r2,r2
ldl	%2A+_u,rr2
ld	r2,%11C+_u
L9012:
ld	%28+_u,r2
push	@SP,r13
call	_readi
inc	SP,#%2
ld	r2,%1E+_u
inc	r2,#%1
ldb	rl3,@r2
xorb	rh3,rh3
and	r3,#%10
jr	ne	L63
bit	%6(r13),#%B
jr	eq	L64
test	%16+_u
jr	eq	L64
ld	r2,%A(r13)
ld	%16+_u,r2
ld	r2,%1E+_u
inc	r2,#%8
ld	r3,%A(r13)
ld	@r2,r3
L64:
bit	%6(r13),#%A
jr	eq	L58
ld	r2,%C(r13)
ld	%18+_u,r2
jr	L58
L63:
push	@SP,#%5
push	@SP,%1E+_u
call	_psignal
inc	SP,#%4
L58:
ld	%A8+_u,r10
ld	%AA+_u,r12
ld	%AC+_u,r9
ld	r2,r11
ldb	%113+_u,rl2
push	@SP,#%2
push	@SP,r11
push	@SP,r9
push	@SP,r12
push	@SP,r10
call	_estabur
inc	SP,#%A
L38:
ld	r2,-%E(FP)
jp	cret
end _getxfil
G	_setregs	PR
~~setregs:
E
call	csv
~rp:=r13
~cp:=r12
~i:=r11
ld	r13,#%D2+_u
jr	L71
L9021:
ld	r2,@r13
and	r2,#%1
jr	ne	L73
clr	@r13
L73:
inc	r13,#%2
L71:
cp	r13,#%F4+_u
jr	c	L9021
ld	r12,#_regloc
jr	L75
L9023:
ld	r2,r12
inc	r12,#%1
ldb	rl3,@r2
xorb	rh3,rh3
sla	r3,#%1
ld	r2,r3
add	r2,%104+_u
clr	@r2
L75:
cp	r12,#%8+_regloc
jr	c	L9023
clr	%22+_u
clr	%24+_u
bit	%118+_u,#%8
jr	eq	L77
ld	r2,%104+_u
add	r2,#%18
ld	r3,%128+_u
jr	L9025
L77:
ld	r2,%104+_u
add	r2,#%18
ld	r3,%122+_u
L9025:
res	r3,#%0
ld	@r2,r3
ld	r13,#%15C+_u
jr	L79
L9027:
ld	r2,r13
inc	r13,#%2
clr	@r2
L79:
cp	r13,#%1EC+_u
jr	c	L9027
xor	r11,r11
jr	L81
L9029:
bitb	%8A+_u(r11),#%0
jr	eq	L83
ld	r2,r11
sla	r2,#%1
add	r2,#%62+_u
push	@SP,@r2
call	_closef
inc	SP,#%2
ld	r2,r11
sla	r2,#%1
add	r2,#%62+_u
clr	@r2
resb	%8A+_u(r11),#%0
L83:
inc	r11,#%1
L81:
cp	r11,#%14
jr	lt	L9029
push	@SP,#%E
push	@SP,#%140+_u
push	@SP,#%32+_u
call	_bcopy
inc	SP,#%6
jp	cret
end _setregs
G	_rexit	PR
~~rexit:
E
call	csv
~uap:=r13
ld	r13,%20+_u
ld	r2,@r13
and	r2,#%FF
sla	r2,#%8
push	@SP,r2
call	_exit
inc	SP,#%2
jp	cret
end _rexit
G	_exit	PR
~~exit:
E
call	csv
~rv:=%4
~i:=r13
~p:=r12
~q:=r11
~f:=r10
ld	r12,%1E+_u
ldb	rl2,%1(r12)
xorb	rh2,rh2
and	r2,#-%51
ldb	%1(r12),rl2
clr	%1A(r12)
xor	r13,r13
jr	L91
L9031:
ld	r2,r13
sla	r2,#%1
add	r2,#%D2+_u
ld	@r2,#%1
inc	r13,#%1
L91:
cp	r13,#%11
jr	lt	L9031
xor	r13,r13
jr	L94
L9033:
ld	r2,r13
sla	r2,#%1
add	r2,#%62+_u
ld	r10,@r2
ld	r2,r13
sla	r2,#%1
add	r2,#%62+_u
clr	@r2
push	@SP,r10
call	_closef
inc	SP,#%2
inc	r13,#%1
L94:
cp	r13,#%14
jr	lt	L9033
push	@SP,%2E+_u
call	_plock
inc	SP,#%2
push	@SP,%2E+_u
call	_iput
inc	SP,#%2
test	%30+_u
jr	eq	L97
push	@SP,%30+_u
call	_plock
inc	SP,#%2
push	@SP,%30+_u
call	_iput
inc	SP,#%2
L97:
call	_xfree
push	@SP,%10(r12)
push	@SP,%12(r12)
push	@SP,#_coremap
call	_mfree
inc	SP,#%6
ldb	@r12,#%5
ld	r2,%4(FP)
ld	%10(r12),r2
ldl	rr2,%FC+_u
addl	rr2,%F4+_u
ldl	%12(r12),rr2
ldl	rr2,%100+_u
addl	rr2,%F8+_u
ldl	%16(r12),rr2
xor	r13,r13
ld	r11,#_proc
jr	L98
L9036:
ld	r0,%E(r11)
cp	r0,%C(r12)
jr	ne	L101
ld	%E(r11),#%1
ldb	rl2,@r11
xorb	rh2,rh2
cp	r2,#%5
jr	ne	L102
inc	r13,#%1
jr	L100
L102:
ldb	rl2,@r11
xorb	rh2,rh2
cp	r2,#%6
jr	ne	L100
push	@SP,r11
call	_setrun
jr	L9034
L101:
ld	r0,%C(r11)
cp	r0,%E(r12)
jr	ne	L100
push	@SP,r11
call	_wakeup
L9034:
inc	SP,#%2
L100:
add	r11,#%1C
L98:
cp	r11,_max_pro
jr	ule	L9036
test	r13
jr	eq	L107
push	@SP,#%1C+_proc
call	_wakeup
inc	SP,#%2
L107:
call	_swtch
jp	cret
end _exit
G	_wait	PR
~~wait:
E
call	csv
~f:=r13
~p:=r12
xor	r13,r13
L111:
ld	r12,#_proc
jr	L112
L9038:
ld	r2,%1E+_u
inc	r2,#%C
ld	r0,@r2
cp	r0,%E(r12)
jr	ne	L114
inc	r13,#%1
ldb	rl2,@r12
xorb	rh2,rh2
cp	r2,#%5
jr	ne	L116
ld	r2,%C(r12)
ld	%22+_u,r2
ld	r2,%10(r12)
ld	%24+_u,r2
ldl	rr2,%FC+_u
addl	rr2,%12(r12)
ldl	%FC+_u,rr2
ldl	rr2,%100+_u
addl	rr2,%16(r12)
ldl	%100+_u,rr2
clr	%C(r12)
clr	%E(r12)
clr	%A(r12)
clr	%6(r12)
clrb	%1(r12)
clr	%14(r12)
clrb	@r12
cp	r12,_max_pro
jr	ne	L110
L118:
ld	r2,_max_pro
sub	r2,#%1C
ld	_max_pro,r2
testb	@r2
jr	ne	L110
jr	L118
L116:
ldb	rl2,@r12
xorb	rh2,rh2
cp	r2,#%6
jr	ne	L114
ldb	rl2,%1(r12)
and	r2,#%20
jr	ne	L114
setb	%1(r12),#%5
ld	r2,%C(r12)
ld	%22+_u,r2
push	@SP,r12
call	_fsig
inc	SP,#%2
sla	r2,#%8
or	r2,#%7F
ld	%24+_u,r2
jr	L110
L114:
add	r12,#%1C
L112:
cp	r12,_max_pro
jr	ule	L9038
test	r13
jr	eq	L122
push	@SP,#%1E
push	@SP,%1E+_u
call	_sleep
inc	SP,#%4
jr	L111
L122:
ldb	%13+_u,#%A
L110:
jp	cret
end _wait
G	_fork	PR
~~fork:
E
call	csv
~p1:=r13
~p2:=r12
~a:=r11
~size:=r10
ld	r10,%AA+_u
inc	r10,#%1
srl	r10,#%1
inc	r10,#%2
ld	r2,r10
ld	r3,#%100
ld	r4,%104+_u
inc	r4,#%10
ld	r5,@r4
srl	r5,#%8
sub	r3,r5
inc	r3,#%1
srl	r3,#%1
add	r2,r3
ld	r10,r2
push	@SP,r10
push	@SP,#_swapmap
call	_malloc
inc	SP,#%4
ld	r11,r2
test	r11
jr	ne	L126
ldb	%13+_u,#%C
jr	L127
L126:
push	@SP,r11
push	@SP,r10
push	@SP,#_swapmap
call	_mfree
inc	SP,#%6
xor	r11,r11
xor	r12,r12
ld	r13,#_proc
jr	L128
L9040:
testb	@r13
jr	ne	L131
test	r12
jr	ne	L131
ld	r12,r13
jr	L130
L131:
ld	r0,%8(r13)
cp	r0,%16+_u
jr	ne	L130
testb	@r13
jr	eq	L130
inc	r11,#%1
L130:
add	r13,#%1C
L128:
cp	r13,#%348+_proc
jr	c	L9040
test	r12
jr	eq	L6004
test	%16+_u
jr	eq	L134
cp	r12,#%32C+_proc
jr	eq	L6004
cp	r11,#%F
jr	le	L134
L6004:
ldb	%13+_u,#%B
jr	L127
L134:
cp	r12,_max_pro
jr	ule	L135
ld	_max_pro,r12
L135:
ld	r13,%1E+_u
call	_newproc
test	r2
jr	eq	L136
ld	r2,%C(r13)
ld	%22+_u,r2
ldl	rr2,_time
ldl	%14E+_u,rr2
xor	r0,r0
ld	r1,r0
ldl	%100+_u,rr0
ld	r1,r0
ldl	%F8+_u,rr0
ld	r1,r0
ldl	%FC+_u,rr0
ld	r1,r0
ldl	%F4+_u,rr0
jr	L125
L136:
ld	r2,%C(r12)
ld	%22+_u,r2
L127:
ld	r2,%104+_u
add	r2,#%18
inc	@r2,#%2
L125:
jp	cret
end _fork
G	_sbreak	PR
~~sbreak:
E
call	csv
dec	SP,#%2
~a:=r13
~n:=r12
~d:=r11
~x:=%FFF2
ld	r2,%20+_u
ld	r12,@r2
add	r12,#%FF
srl	r12,#%8
ld	r11,r12
sub	r11,%AA+_u
jr	mi	L140
jr	eq	L140
ld	r2,%1E+_u
inc	r2,#%10
ld	r13,@r2
add	r13,r12
jr	L141
L9042:
dec	r13,#%1
push	@SP,r13
call	_clearse
inc	SP,#%2
L141:
ld	r2,r11
dec	r11,#%1
test	r2
jr	ne	L9042
L140:
ld	%AA+_u,r12
jp	cret
end _sbreak
I
L6:
BV %4F;BV %75;BV %74;BV %20;BV %6F;BV %66;BV %20;BV %73;BV %77;BV %61;BV %70;BV %0
end c_
