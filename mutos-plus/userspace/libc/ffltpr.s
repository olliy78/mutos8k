! mutos-plus: stub for the float output (V7 ffltpr.s, plan 63), 10 B text, same entry semantics as pfloat/pscien/pgen of fltpr.s !
! libc.a order: fltpr, doprnt, ffltpr: fltpr is linked only through fltused (c1), otherwise this stub satisfies doprnt !
! pscien: argument pointer r13 advances over the 8-byte double, one character (question mark) goes to the buffer at r10 !
! taken over from userspace/libc_alt/cat/ffltpr.s, the stub of the shipped programs !
ffltpr_ module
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
G	pfloat	PR
E
pfloat:
end pfloat
G	pgen	PR
E
pgen:
end pgen
G	pscien	PR
E
pscien:
	inc	r13,#8
	ldb	@r10,#%3F
	inc	r10,#1
	ret
end pscien
end ffltpr_
