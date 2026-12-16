! Test replacement of the libc members _sbrk/_brk (plan 53 B2a step 3): behaves like the fixed userspace/libc/sbrk.s, !
! but a growing _sbrk (increment > 0) fails with ENOMEM (errno 12, result -1, break unchanged) after the first @K@ successful growths. !
! @K@ is replaced by tools/plus/speichertest.py.  Linked BEFORE -lc, so the libc member sbrk.o is not pulled (it defines the same two symbols). !
sbfail_ module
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
X	cerror	PR;
X	_end	PR;
G	_sbrk	PR
E
_sbrk:
	push	@r15,r14
	ld	r14,r15
	ld	r0,%0004(r14)
	ld	r1,nd
	or	r0,r0
	jp	eq,$1
	jp	mi,$2
	ld	r2,cnt
	or	r2,r2
	jp	eq,$3
	dec	r2,#1
	ld	cnt,r2
	add	r0,r1
	jp	ult,$3
	jp	$4
$2:
	add	r0,r1
	jp	uge,$3
$4:
	sc	#%11
	jp	ult,cerror
	ld	nd,r0
$1:
	ld	r2,r1
	pop	r14,@r15
	ret
$3:
	ld	r4,#%000C
	jp	cerror
end _sbrk
G	_brk	PR
E
_brk:
	push	@r15,r14
	ld	r14,r15
	ld	r0,%0004(r14)
	sc	#%11
	jp	ult,cerror
	ld	nd,r0
	xor	r2,r2
	pop	r14,@r15
	ret
end _brk
I
nd:
WV _end
cnt:
WV @K@
end sbfail_
