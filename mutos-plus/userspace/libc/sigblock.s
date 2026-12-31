! MUTOS-plus (plan 69 J3): long sigblock(long mask), system call 50: add to the signal mask, the old mask !
sigblock_ module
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
G	_sigbloc	PR
E
_sigbloc:
	call	csv
	ldm	r0,%0004(r14),#2
	sc	#%32
	ldl	rr2,rr4
	jp	cret
end _sigbloc
end sigblock_
