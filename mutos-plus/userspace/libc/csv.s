! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
! MUTOS-plus (plan 71 A1): r14 is set by ONE instruction (lda, same size); with ld + inc a signal could hit between them and !
! longjmp() from its handler would walk a wrong frame chain. !
csv_ module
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
G	csv	PR
E
csv:
	ld	r1,@r15
	dec	r15,#12
	ldm	@r15,r8,#7
	lda	r14,%000C(r15)
	jp	@r1
end csv
G	cret	PR
E
cret:
	ld	r5,r14
	ldm	r8,%FFF4(r5),#7
	ld	r15,r5
	inc	r15,#2
	ret
end cret
end csv_
