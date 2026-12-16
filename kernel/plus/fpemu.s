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
	call	getu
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
	jp	ne,sins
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
	call	slotc
	ld	r9,r1
	jr	cmp1
cz:
	cp	r10,#%20
	jp	ne,sins
	clr	r9
cmp1:
	ldm	r0,@r8,#4
	call	key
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
	call	key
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
	jp	ok
rgd:
	test	r10
	jr	ne,rgx
	clr	r4
	clr	r5
	clr	r6
	clr	r7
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
	jp	ok
rgop:
	ld	r0,r10
	and	r0,#%080F
	jp	ne,sins
	call	slotc
	ldm	r4,@r1,#4
	ld	r0,r10
	and	r0,#%C0F0
	cp	r0,#%8000
	jr	eq,stor
	cp	r0,#%8090
	jp	ne,sins
	xor	r4,#%8000
stor:
	ldm	@r8,r4,#4
	jp	ok
ctl8:
	ld	r0,r10
	and	r0,#%F0FF
	cp	r0,#%C001
	jp	ne,sins
	ld	r0,r11
	and	r0,#%00F7
	cp	r0,#%50
	jp	ne,sins
	ld	r0,r10
	srl	r0,#8
	and	r0,#%0F
	cp	r0,#13
	jp	uge,sins
	bit	r0,#0
	jp	ne,sins
	call	regp
	bit	r11,#3
	jr	ne,cw
	ldl	rr2,%40(r13)
	xor	r3,#2
	ldl	@r1,rr2
	jp	ok
cw:
	ldl	rr2,@r1
	xor	r3,#2
	ldl	%40(r13),rr2
	jp	ok
mem:
	clr	r9
	cp	r0,#%4F
	jr	ne,m1
	ld	r0,%12(r15)
	add	r0,#4
	ld	r1,#2
	call	getu
	jp	ne,sbus
	ld	r9,%48(r13)
m1:
	ld	r0,r11
	and	r0,#%F0
	srl	r0,#4
	jr	ne,m2
	bit	r11,#14
	jp	eq,sins
	jr	m3
m2:
	call	regp
	add	r9,@r1
m3:
	ld	r0,r11
	and	r0,#7
	cp	r0,#4
	jp	ne,sins
	ld	r0,r10
	and	r0,#%080D
	cp	r0,#1
	jp	ne,sins
	call	slotc
	ld	r8,r1
	ld	r0,r10
	and	r0,#%C0F0
	cp	r0,#%8000
	jr	eq,mgo
	bit	r11,#3
	jp	ne,sins
	cp	r0,#%8090
	jp	ne,sins
mgo:
	bit	r11,#3
	jr	ne,mstor
	ld	r0,r9
	ld	r1,#8
	bit	r10,#1
	jr	ne,mld8
	ld	r1,#4
mld8:
	call	getu
	jp	ne,sbus
	bit	r10,#1
	jr	eq,msing
	ldm	r4,%48(r13),#4
	jr	mop
msing:
	call	s2d
mop:
	bit	r10,#4
	jp	eq,stor
	xor	r4,#%8000
	jp	stor
mstor:
	ldm	r4,@r8,#4
	bit	r10,#1
	ld	r10,#8
	jr	ne,mst8
	call	d2s
	ld	%50(r13),r2
	ld	%52(r13),r3
	ld	r8,r13
	add	r8,#%50
	ld	r10,#4
mst8:
	ld	r0,r9
	ld	r1,r10
	call	getu
	jp	ne,sbus
	ld	r0,r9
	ld	r1,r13
	add	r1,#%48
	call	putu
	jp	ne,sbus
	ld	r0,r9
	ld	r1,r8
	call	putu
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
	jp	eq,sfpt
	ldl	rr2,rr4
	res	r2,#15
	cpl	rr2,#%38000000
	jr	ult,d2sz
	subl	rr2,#%38000000
	cpl	rr2,#%0FF00000
	jp	uge,sfpt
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
	jp	uge,sfpt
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
fpend:
end _fpemu
end fpemu
