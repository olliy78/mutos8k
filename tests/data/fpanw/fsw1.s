! Plan 64 U4: loads and stores the eight floating point registers f0..f7 from/to a 64 byte block (fsw.c).  The names do not contain `fp` (the guest as takes it for the constant FP) !
fsw1_ module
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
G	_ldf	PR
E
_ldf:
	ld	r1,%2(r15)
	fldd	f0,@r1
	fldd	f1,%8(r1)
	fldd	f2,%10(r1)
	fldd	f3,%18(r1)
	fldd	f4,%20(r1)
	fldd	f5,%28(r1)
	fldd	f6,%30(r1)
	fldd	f7,%38(r1)
	ret
end _ldf
G	_stf	PR
E
_stf:
	ld	r1,%2(r15)
	fldd	@r1,f0
	fldd	%8(r1),f1
	fldd	%10(r1),f2
	fldd	%18(r1),f3
	fldd	%20(r1),f4
	fldd	%28(r1),f5
	fldd	%30(r1),f6
	fldd	%38(r1),f7
	ret
end _stf
end fsw1_
