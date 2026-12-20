ptrace_ module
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
G	_ptrace	PR
E
_ptrace:
	push	@r15,r14
	ld	r14,r15
	ldm	r0,%0004(r14),#4
	clr	_errno
	sc	#%1A
	jp	ult,cerror
	ld	r2,r4
	pop	r14,@r15
	ret
end _ptrace
end ptrace_
