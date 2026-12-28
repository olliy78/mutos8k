ovsw module
$NONSEGMENTED
constant
	G	:= global
	PR	:= procedure
	E	:= entry
G	_ovsw	PR
E
_ovsw:
	ld	r0,%0002(r15)
	sc	#%80
	ld	r2,r4
	ret
end _ovsw
end ovsw
