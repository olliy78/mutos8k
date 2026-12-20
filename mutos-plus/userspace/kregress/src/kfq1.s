! kfq1.s: assembler part of the floating point test kfq.c (plan 64 U2), details in kfq.c.  _qstub is a code block that kfq.c copies (up to _qset), patches (the word SETFLG 8D01 followed by three NOPs 8D07) and calls.  Names must not contain fp: the guest as takes it for the constant FP (r14) and mangles the symbol !
kfq1_ module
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
G	_qstub	PR
E
_qstub:
	dec	r15,#14
	ldm	@r15,r8,#7
	call	_qset
	ldm	r0,_qreg,#15
	resflg	c,z,s,v
	WV	%8D01
	WV	%8D07;WV	%8D07;WV	%8D07
	clr	r0
	jr	nc,zz1
	set	r0,#7
zz1:
	jr	ne,zz2
	set	r0,#6
zz2:
	jr	pl,zz3
	set	r0,#5
zz3:
	jr	nov,zz4
	set	r0,#4
zz4:
	sub	r15,#28
	ldm	@r15,r1,#14
	ld	r2,r15
	ld	r1,#_qrego
	inc	r1,#2
	ld	r3,#14
	ldir	@r1,@r2,r3
	add	r15,#28
	ld	_qflg,r0
	call	_qdump
	ldm	r8,@r15,#7
	inc	r15,#14
	ret
end _qstub
G	_qset	PR
E
_qset:
	ld	r1,#_qin
	fldd	f0,@r1
	fldd	f1,%8(r1)
	fldd	f2,%10(r1)
	fldd	f3,%18(r1)
	fldd	f4,%20(r1)
	fldd	f5,%28(r1)
	fldd	f6,%30(r1)
	fldd	f7,%38(r1)
	ldl	rr2,%40(r1)
	fldctl	user,rr2
	ret
end _qset
G	_qdump	PR
E
_qdump:
	ld	r1,#_qout
	fldd	@r1,f0
	fldd	%8(r1),f1
	fldd	%10(r1),f2
	fldd	%18(r1),f3
	fldd	%20(r1),f4
	fldd	%28(r1),f5
	fldd	%30(r1),f6
	fldd	%38(r1),f7
	fldctl	rr2,user
	ldl	%40(r1),rr2
	ret
end _qdump
G	_qlong	PR
E
_qlong:
	ld	r1,%2(r15)
	ld	r2,%4(r15)
	ld	r14,@r1
	ld	r15,%2(r1)
	ld	r0,%4(r1)
	ld	@r15,r0
	ret
end _qlong
$SECTION BSS_B
I
G
_qin	L
_qin:
I
$REL	$+%48
G
_qout	L
_qout:
I
$REL	$+%48
G
_qreg	L
_qreg:
I
$REL	$+%20
G
_qrego	L
_qrego:
I
$REL	$+%20
G
_qflg	L
_qflg:
I
$REL	$+%2
$SDEFAULT
end kfq1_
