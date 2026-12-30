! MUTOS-plus (plan 69 J3): long sigsetmask(long mask), system call 51: set the signal mask, the old mask !
sigsetm_ module
$NONSEGMENTED
constant
	FP	:= r14
	SP	:= r15
	X	:= external
	G	:= global
	PR	:= procedure
	E	:= entry
X	csv	PR;
X	cret	PR;
G	_sigsetm	PR
E
_sigsetm:
	call	csv
	ldm	r0,%0004(r14),#2
	sc	#%33
	ldl	rr2,rr4
	jp	cret
end _sigsetm
end sigsetm_
