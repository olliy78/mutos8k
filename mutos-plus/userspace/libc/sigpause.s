! MUTOS-plus (plan 69 J3): sigpause(long mask), system call 52: set the mask and wait for a signal -> -1, EINTR !
sigpause_ module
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
G	_sigpaus	PR
E
_sigpaus:
	call	csv
	ldm	r0,%0004(r14),#2
	sc	#%34
	jp	ult,cerror
	jp	cret
end _sigpaus
end sigpause_
