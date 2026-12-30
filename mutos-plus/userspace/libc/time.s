! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
! MUTOS-plus (plan 71 A1): the frame is made by csv/cret, not by push r14, so that longjmp() finds r8..r13, see setjmp.s. !
! MUTOS-plus (plan 71 A1): a bad pointer is reported (-1, errno EFAULT), success returns 0; V7 ignored it. !
time_ module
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
X	csv	PR;
X	cret	PR;
X	cerror	PR;
G	_time	PR
E
_time:
	call	csv
	sc	#%0D
	ldl	rr2,rr4
	ld	r1,%0004(r14)
	test	r1
	jr	eq,$1
	ldl	@r1,rr2
$1:
	jp	cret
end _time
G	_ftime	PR
E
_ftime:
	call	csv
	ld	r0,%0004(r14)
	sc	#%23
	jp	ult,cerror
	xor	r2,r2
	jp	cret
end _ftime
end time_
