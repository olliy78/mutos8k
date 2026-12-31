! MUTOS-plus (plan 69 J3): long sigstay(long mask, int on), system call 58: the handlers of mask stay (sigvec.c) !
sigstay_ module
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
X	cerror	PR;
G	_sigstay	PR
E
_sigstay:
	call	csv
	ldm	r0,%0004(r14),#3
	sc	#%3A
	jp	ult,cerror
	ldl	rr2,rr4
	jp	cret
end _sigstay
end sigstay_
