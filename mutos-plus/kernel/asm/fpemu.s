fpemu module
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
! Plan 64 U2: floating point emulation of the extended instructions (EPA) for user programs, called by trap() under PLUSCFG:  int fpemu(rp, ip):  rp = &r0 of trap(), ip = user address of the instruction.  Result 0 = done (frame pc advanced), else the signal number (4 SIGINS, 8 SIGFPT, 10 SIGBUS) and nothing is changed.  State in u_fparea: f0..f7 (IEEE double, big endian) at +0, user at +64 stored as user XOR 2 (a zeroed area means mode rz), staging for user data at +72 and +80.  Model: tools/plus/fpmodell.py.  Registers: r12 rp, r13 u_fparea, r14 stack base (every error leaves through fexit), r11 w0, r10 w1, r9 operand address, r8 slot of the destination register, rq4 source value, r0..r7 scratch !
G	_fpemu	PR
E
_fpemu:
	dec	r15,#14
	ldm	@r15,r8,#7
	ld	r14,r15
	ld	r12,%10(r15)
	ld	r13,#_u+%15C
	ld	r0,%12(r15)
	ld	r1,#4
	calr	getu
	jr	ne,sbus
	ld	r11,%48(r13)
	ld	r10,%4A(r13)
	ld	r0,r11
	srl	r0,#8
	cp	r0,#%8E
	jr	eq,regreg
	cp	r0,#%8F
	jp	eq,ctl8
	cp	r0,#%0F
	jp	eq,mem
	cp	r0,#%4F
	jp	eq,mem
sins:
	ld	r2,#4
	jr	fexit
sfpt:
	ld	r2,#8
	jr	fexit
sbus:
	ld	r2,#10
fexit:
	ld	r15,r14
	ldm	r8,@r15,#7
	inc	r15,#14
	ret
ok:
	bit	r11,#14
	jr	eq,ok2
	inc	%18(r12),#2
ok2:
	clr	r2
	jr	fexit
getu:
	ld	r2,r13
	add	r2,#%48
	push	@r15,r1
	push	@r15,r2
	push	@r15,r0
	call	_copyin
	inc	r15,#6
	test	r2
	ret
putu:
	push	@r15,r10
	push	@r15,r0
	push	@r15,r1
	call	_copyout
	inc	r15,#6
	test	r2
	ret
regp:
	ld	r1,r0
	cp	r1,#15
	jr	eq,rgsp
	sll	r1,#1
	cp	r1,#16
	jr	ult,rgrel
	sub	r1,#36
rgrel:
	add	r1,r12
	ret
rgsp:
	ld	r1,r12
	add	r1,#16
	ret
slotc:
	ld	r1,r10
	srl	r1,#5
	and	r1,#%38
	add	r1,r13
	ret
key:
	ld	r8,r0
	and	r8,#%7FF0
	jr	ne,k1
	clr	r0
	clr	r1
	clr	r2
	clr	r3
k1:
	bit	r0,#15
	jr	eq,kp
	com	r0
	com	r1
	com	r2
	com	r3
	ret
kp:
	xor	r0,#%8000
	ret
regreg:
	ld	r0,r11
	and	r0,#%008B
	jr	ne,x0i
	ld	r8,r11
	and	r8,#%F0
	srl	r8,#1
	add	r8,r13
	bit	r11,#2
	jr	ne,rgd
	ld	r0,r10
	and	r0,#%F8FF
	cp	r0,#%4020
	jr	ne,cz
	calr	slotc
	ld	r9,r1
	jr	cmp1
cz:
	cp	r10,#%20
	jr	ne,x0i
	clr	r9
cmp1:
	ldm	r0,@r8,#4
	calr	key
	ldl	rr4,rr0
	ldl	rr6,rr2
	test	r9
	jr	ne,cb
	ld	r0,#%8000
	clr	r1
	clr	r2
	clr	r3
	jr	cmpf
cb:
	ldm	r0,@r9,#4
	calr	key
cmpf:
	cpl	rr4,rr0
	jr	ne,c1
	cpl	rr6,rr2
	jr	ne,c1
	ld	r0,#%40
	jr	cfl
c1:
	ld	r0,#%A0
	jr	ult,cfl
	clr	r0
cfl:
	ld	r1,%14(r12)
	and	r1,#%FF0F
	or	r1,r0
	ld	%14(r12),r1
	jr	x0o
x0o:
	jp	ok
x0i:
	jp	sins
rgd:
	test	r10
	jr	ne,rgx
	calr	s2dz
	jr	stor
rgx:
	cp	r11,#%8E04
	jr	ne,rgop
	ld	r0,r10
	and	r0,#%FFF9
	cp	r0,#%C640
	jr	ne,rgop
	ld	r1,%42(r13)
	and	r1,#%FFF0
	ld	r0,r10
	and	r0,#%0F
	xor	r0,#2
	or	r1,r0
	ld	%42(r13),r1
	jr	x0o
rgop:
	ld	r0,r10
	and	r0,#%080F
	jr	ne,x0i
	calr	slotc
	ldm	r4,@r1,#4
	ld	r0,r10
	and	r0,#%C0F0
	cp	r0,#%8000
	jr	eq,stor
	cp	r0,#%8090
	jr	eq,fng
	cp	r0,#%4080
	jr	ult,x0i
	cp	r0,#%40B0
	jr	ugt,x0i
	jp	arith
fng:
	xor	r4,#%8000
stor:
	ldm	@r8,r4,#4
	jr	x1o
ctl8:
	ld	r0,r10
	and	r0,#%C0FD
	cp	r0,#%8021
	jp	eq,ili
	ld	r0,r10
	and	r0,#%F0FF
	cp	r0,#%C001
	jr	ne,x1i
	ld	r0,r11
	and	r0,#%00F7
	cp	r0,#%50
	jr	ne,x1i
	ld	r0,r10
	srl	r0,#8
	and	r0,#%0F
	cp	r0,#13
	jr	uge,x1i
	bit	r0,#0
	jr	ne,x1i
	calr	regp
	bit	r11,#3
	jr	ne,cw
	ldl	rr2,%40(r13)
	xor	r3,#2
	ldl	@r1,rr2
	jr	x1o
cw:
	ldl	rr2,@r1
	xor	r3,#2
	ldl	%40(r13),rr2
	jr	x1o
x1o:
	jp	ok
x1b:
	jp	sbus
x1i:
	jp	sins
mem:
	clr	r9
	cp	r0,#%4F
	jr	ne,m1
	ld	r0,%12(r15)
	add	r0,#4
	ld	r1,#2
	calr	getu
	jr	ne,x1b
	ld	r9,%48(r13)
m1:
	ld	r0,r11
	and	r0,#%F0
	srl	r0,#4
	jr	ne,m2
	bit	r11,#14
	jr	eq,x1i
	jr	m3
m2:
	calr	regp
	add	r9,@r1
m3:
	ld	r0,r11
	and	r0,#7
	cp	r0,#4
	jr	ne,x1i
	ld	r0,r10
	and	r0,#%080D
	cp	r0,#1
	jr	ne,x1i
	calr	slotc
	ld	r8,r1
	ld	r0,r10
	and	r0,#%C0F0
	cp	r0,#%8000
	jr	eq,mgo
	bit	r11,#3
	jr	ne,x1i
	cp	r0,#%8090
	jr	eq,mgo
	cp	r0,#%4080
	jr	ult,x1i
	cp	r0,#%40B0
	jr	ugt,x1i
mgo:
	bit	r11,#3
	jr	ne,mstor
	ld	r0,r9
	ld	r1,#8
	bit	r10,#1
	jr	ne,mld8
	ld	r1,#4
mld8:
	calr	getu
	jr	ne,x1b
	bit	r10,#1
	jr	eq,msing
	ldm	r4,%48(r13),#4
	jr	mop
msing:
	calr	s2d
mop:
	bit	r10,#14
	jp	ne,arith
	bit	r10,#4
	jp	eq,stor
	xor	r4,#%8000
	jp	stor
mstor:
	ldm	r4,@r8,#4
	bit	r10,#1
	ld	r10,#8
	jr	ne,mst8
	calr	d2s
	ld	%50(r13),r2
	ld	%52(r13),r3
	ld	r8,r13
	add	r8,#%50
	ld	r10,#4
mst8:
	ld	r0,r9
	ld	r1,r10
	calr	getu
	jr	ne,x1b
	ld	r0,r9
	ld	r1,r13
	add	r1,#%48
	calr	putu
	jr	ne,x1b
	ld	r0,r9
	ld	r1,r8
	calr	putu
	jp	ne,sbus
	jp	ok
s2d:
	ldl	rr0,%48(r13)
	ld	r2,r0
	and	r2,#%7F80
	jr	eq,s2dz
	cp	r2,#%7F80
	jp	eq,sfpt
	ld	r4,r0
	and	r4,#%8000
	ld	r6,r1
	and	r6,#7
	sll	r6,#13
	clr	r7
	res	r0,#15
	srll	rr0,#3
	addl	rr0,#%38000000
	or	r0,r4
	ld	r4,r0
	ld	r5,r1
	ret
s2dz:
	clr	r4
	clr	r5
	clr	r6
	clr	r7
	ret
d2s:
	ld	r0,r4
	and	r0,#%7FF0
	jr	eq,d2sz
	cp	r0,#%7FF0
	jr	eq,x2f
	ldl	rr2,rr4
	res	r2,#15
	cpl	rr2,#%38000000
	jr	ult,d2sz
	subl	rr2,#%38000000
	cpl	rr2,#%0FF00000
	jr	uge,x2f
	slll	rr2,#3
	ld	r1,r6
	srl	r1,#13
	or	r3,r1
	ld	r1,r6
	and	r1,#%1FFF
	cp	r1,#%1000
	jr	ult,d2sn
	jr	ugt,d2si
	test	r7
	jr	ne,d2si
	bit	r3,#0
	jr	eq,d2sn
d2si:
	addl	rr2,#1
d2sn:
	cpl	rr2,#%7F800000
	jr	uge,x2f
	cpl	rr2,#%00800000
	jr	ult,d2sz
	ld	r1,r4
	and	r1,#%8000
	or	r2,r1
	ret
d2sz:
	clr	r2
	clr	r3
	ret
ili:
	ld	r0,r11
	and	r0,#%0087
	jr	ne,x2i
	ld	r8,r11
	and	r8,#%F0
	srl	r8,#1
	add	r8,r13
	ld	r0,r10
	srl	r0,#8
	and	r0,#%0F
	ld	r9,r0
	ld	r4,#12
	ldk	r5,#1
	bit	r10,#1
	jr	eq,il1
	ld	r4,#8
	ldk	r5,#3
il1:
	cp	r9,r4
	jr	gt,x2i
	and	r5,r9
	jr	ne,x2i
	ld	r0,r9
	calr	regp
	ld	r9,r1
	bit	r11,#3
	jr	eq,ist
	push	@r15,r8
	push	@r15,r10
	push	@r15,r11
	bit	r10,#1
	jr	ne,ilq
	ldl	rr2,@r9
	ld	r0,r2
	sra	r0,#15
	ld	r1,r0
	jr	il2
ilq:
	ldm	r0,@r9,#4
il2:
	ld	r13,r0
	and	r13,#%8000
	ld	r4,r0
	or	r4,r1
	or	r4,r2
	or	r4,r3
	jr	eq,x2r
	test	r13
	jr	eq,il4
	calr	ngl
il4:
	clr	r12
	clr	r11
	calr	pak
	jr	x2r
x2o:
	jp	ok
x2r:
	jp	rslt
x2f:
	jp	sfpt
x2i:
	jp	sins
ist:
	ldm	r0,@r8,#4
	ld	r4,r0
	and	r4,#%7FF0
	cp	r4,#%7FF0
	jr	eq,x2f
	clr	r13
	test	r4
	jr	ne,is1
	calr	pzr
	jr	iq5
is1:
	calr	unp
	ld	r4,#1085
	sub	r4,r12
	cp	r4,#%FFFF
	jr	lt,x2f
	test	r4
	jr	mi,ilf
	cp	r4,#64
	jr	lt,is2
	calr	pzr
	jr	iq5
is2:
	clr	r5
	clr	r6
	test	r4
	jr	eq,iq2
iq3:
	srl	r0,#1
	rrc	r1,#1
	rrc	r2,#1
	rrc	r3,#1
	ld	r7,r5
	or	r6,r7
	clr	r5
	adc	r5,r5
	djnz	r4,iq3
iq2:
	ld	r7,_u+%19E
	and	r7,#6
	jr	eq,iq5
	test	r5
	jr	eq,iq5
	test	r6
	jr	ne,iq4
	bit	r3,#0
	jr	eq,iq5
iq4:
	clr	r7
	addl	rr2,#1
	adc	r1,r7
	adc	r0,r7
	jr	iq5
ilf:
	addl	rr2,rr2
	adc	r1,r1
	adc	r0,r0
iq5:
	bit	r10,#1
	jr	ne,iq6
	ld	r4,r0
	or	r4,r1
	jr	ne,x2f
	ldl	rr0,rr2
	clr	r2
	clr	r3
iq6:
	bit	r0,#15
	jr	eq,iq7
	test	r13
	jr	eq,x2f
	ld	r4,r0
	sub	r4,#%8000
	or	r4,r1
	or	r4,r2
	or	r4,r3
	jr	ne,x2f
iq7:
	test	r13
	jr	eq,iq8
	calr	ngl
iq8:
	clr	r11
	bit	r10,#1
	jr	ne,iq9
	ldl	@r9,rr0
	jr	x2o
iq9:
	ldm	@r9,r0,#4
	jr	x2o
arith:
	push	@r15,r8
	push	@r15,r10
	push	@r15,r11
	ldm	r0,@r8,#4
	ld	r8,r0
	and	r8,#%7FF0
	cp	r8,#%7FF0
	jr	eq,x2f
	ld	r9,r4
	and	r9,#%7FF0
	cp	r9,#%7FF0
	jr	eq,x2f
	ld	r12,r10
	and	r12,#%00F0
	cp	r12,#%A0
	jp	eq,dv
	cp	r12,#%B0
	jp	eq,ml
	cp	r12,#%90
	jr	ne,ad
	xor	r4,#%8000
ad:
	test	r9
	jr	ne,ad1
	test	r8
	jp	ne,rslt
zr:
	calr	pzr
	jp	rslt
ad1:
	test	r8
	jr	ne,adn
	ldl	rr0,rr4
	ldl	rr2,rr6
	jp	rslt
adn:
	ld	r8,r0
	and	r8,#%7FFF
	ld	r9,r4
	and	r9,#%7FFF
	cp	r8,r9
	jr	ne,scx
	cp	r1,r5
	jr	ne,scx
	cp	r2,r6
	jr	ne,scx
	cp	r3,r7
scx:
	jr	uge,nsw
	calr	xch
nsw:
	calr	unp
	push	@r15,r12
	push	@r15,r13
	calr	xch
	calr	unp
	pop	r8,@r15
	pop	r9,@r15
	ld	r10,r9
	sub	r10,r12
	cp	r10,#64
	jr	lt,al
	clr	r0
	clr	r1
	clr	r2
	ldk	r3,#1
	jr	sg
al:
	clr	r11
	test	r10
	jr	eq,al3
al2:
	srl	r0,#1
	rrc	r1,#1
	rrc	r2,#1
	rrc	r3,#1
	jr	nc,al4
	ldk	r11,#1
al4:
	djnz	r10,al2
al3:
	or	r3,r11
sg:
	cp	r8,r13
	jr	ne,sb
	addl	rr6,rr2
	adc	r5,r1
	adc	r4,r0
	jr	pk
sb:
	subl	rr6,rr2
	sbc	r5,r1
	sbc	r4,r0
	ld	r0,r4
	or	r0,r5
	or	r0,r6
	or	r0,r7
	jr	ne,pk
	calr	pzr
	jp	rslt
pk:
	ld	r12,r9
	sub	r12,#1085
	ld	r13,r8
	ldl	rr0,rr4
	ldl	rr2,rr6
	clr	r11
	calr	pak
rslt:
	pop	r11,@r15
	pop	r10,@r15
	pop	r8,@r15
	ld	r12,%10(r14)
	ld	r13,#_u+%15C
	ldm	@r8,r0,#4
	jr	x3o
ml:
	test	r8
	jr	eq,zr
	test	r9
	jr	eq,zr
	calr	unp
	push	@r15,r12
	push	@r15,r13
	calr	xch
	calr	unp
	pop	r8,@r15
	pop	r9,@r15
	add	r12,r9
	sub	r12,#2106
	xor	r13,r8
	push	@r15,r12
	push	@r15,r13
	ldl	rr8,rr4
	ldl	rr10,rr6
	ldl	rr4,rr0
	ldl	rr6,rr2
	clr	r0
	clr	r1
	clr	r2
	clr	r3
	ld	r12,#64
ml1:
	bit	r7,#0
	jr	eq,ml2
	addl	rr2,rr10
	adc	r1,r9
	adc	r0,r8
	jr	ml3
ml2:
	resflg	c
ml3:
	rrc	r0,#1
	rrc	r1,#1
	rrc	r2,#1
	rrc	r3,#1
	rrc	r4,#1
	rrc	r5,#1
	rrc	r6,#1
	rrc	r7,#1
	djnz	r12,ml1
	ld	r11,r4
	or	r11,r5
	or	r11,r6
	or	r11,r7
	pop	r13,@r15
	pop	r12,@r15
	calr	pak
	jr	x3r
dv:
	test	r9
	jr	eq,x3f
	test	r8
	jp	eq,zr
	calr	unp
	push	@r15,r12
	push	@r15,r13
	calr	xch
	calr	unp
	pop	r8,@r15
	pop	r9,@r15
	sub	r9,r12
	sub	r9,#54
	xor	r13,r8
	push	@r15,r9
	push	@r15,r13
	calr	xch
	clr	r8
	clr	r9
	clr	r10
	clr	r11
	ld	r12,#55
dl:
	addl	rr10,rr10
	adc	r9,r9
	adc	r8,r8
	cpl	rr0,rr4
	jr	ult,dn
	jr	ne,dg
	cpl	rr2,rr6
	jr	ult,dn
dg:
	subl	rr2,rr6
	sbc	r1,r5
	sbc	r0,r4
	inc	r11,#1
dn:
	addl	rr2,rr2
	adc	r1,r1
	adc	r0,r0
	djnz	r12,dl
	ld	r12,r0
	or	r12,r1
	or	r12,r2
	or	r12,r3
	ldl	rr0,rr8
	ldl	rr2,rr10
	ld	r11,r12
	pop	r13,@r15
	pop	r12,@r15
	calr	pak
	jr	x3r
ngl:
	com	r0
	com	r1
	com	r2
	com	r3
	clr	r4
	addl	rr2,#1
	adc	r1,r4
	adc	r0,r4
	ret
x3o:
	jp	ok
x3r:
	jp	rslt
x3f:
	jp	sfpt
xch:
	ex	r0,r4
	ex	r1,r5
	ex	r2,r6
	ex	r3,r7
	ret
unp:
	ld	r12,r0
	srl	r12,#4
	and	r12,#%07FF
	ld	r13,r0
	and	r13,#%8000
	and	r0,#%000F
	or	r0,#%0010
	ld	r11,#10
shlp:
	addl	rr2,rr2
	adc	r1,r1
	adc	r0,r0
	djnz	r11,shlp
	ret
pak:
pk1:
	bit	r0,#15
	jr	ne,pk2
	addl	rr2,rr2
	adc	r1,r1
	adc	r0,r0
	dec	r12,#1
	jr	pk1
pk2:
	test	r11
	jr	eq,pk3
	or	r3,#1
pk3:
	add	r12,#1086
	jp	mi,pzr
	cp	r12,#2046
	jr	gt,x3f
	ld	r11,r3
	and	r11,#%07FF
	ldk	r10,#11
pk4:
	srl	r0,#1
	rrc	r1,#1
	rrc	r2,#1
	rrc	r3,#1
	djnz	r10,pk4
	cp	r11,#%0400
	jr	ult,pk6
	jr	ugt,pk5
	bit	r3,#0
	jr	eq,pk6
pk5:
	clr	r10
	addl	rr2,#1
	adc	r1,r10
	adc	r0,r10
pk6:
	ld	r10,r12
	dec	r10,#1
	sll	r10,#4
	add	r0,r10
	ld	r10,r0
	srl	r10,#4
	and	r10,#%07FF
	jr	eq,pzr
	cp	r10,#%07FF
	jr	eq,x3f
	or	r0,r13
	ret
pzr:
	clr	r0
	clr	r1
	clr	r2
	clr	r3
	ret
fpend:
end _fpemu
end fpemu
