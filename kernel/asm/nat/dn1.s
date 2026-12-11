dn1 module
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
G
L88D4	L
G	_p_dn1	PR
E
end _p_dn1
I
L88D4:
	BV %F6;BV %F7;BV %F8;BV %F9;BV %FA;BV %FB;BV %FC;BV %08
	BV %0A;BV %0B;BV %0C;BV %FF
end dn1
