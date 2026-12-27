! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
! MUTOS-plus (plan 71 A1): the frame is made by csv/cret, not by push r14, so that longjmp() finds r8..r13, see setjmp.s. !
getgid_ module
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
G	_getgid	PR
E
_getgid:
	call	csv
	sc	#%2F
	ld	r2,r4
	jp	cret
end _getgid
G	_getegid	PR
E
_getegid:
	call	csv
	sc	#%2F
	ld	r2,r5
	jp	cret
end _getegid
end getgid_
