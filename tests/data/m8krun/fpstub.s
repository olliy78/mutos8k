fpstub module
$NONSEGMENTED
constant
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
X	_fpemu	PR
G	_start	PR
E
_start:
	jp	_fpemu
end _start
G	_copyin	PR
E
_copyin:
	ld	r1,%0002(r15)
	ld	r2,%0004(r15)
	ld	r3,%0006(r15)
	ldirb	@r2,@r1,r3
	clr	r2
	ret
end _copyin
G	_copyout	PR
E
_copyout:
	ld	r1,%0002(r15)
	ld	r2,%0004(r15)
	ld	r3,%0006(r15)
	ldirb	@r2,@r1,r3
	clr	r2
	ret
end _copyout
$ABS %C000
G
_u	L
_u:
end fpstub
