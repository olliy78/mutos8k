! MUTOS-plus (plan 69 J1): wait3(&status, options), system call 49 of the EM1024 kernel.  -> pid, 0 with WNOHANG and
  nothing to report, -1 and errno.  status is only stored with a pid.  Link it in front of -lc; J3 puts it into libc.a. !
wait3_ module
$NONSEGMENTED
constant
	X	:= external
	G	:= global
	PR	:= procedure
	E	:= entry
X	cerror	PR;
G	_wait3	PR
E
_wait3:
	push	@r15,r14
	ld	r14,r15
	ld	r0,%0006(r14)
	sc	#%31
	jp	ult,cerror
	ld	r2,r4
	test	r2
	jr	eq,$1
	ld	r1,%0004(r14)
	test	r1
	jr	eq,$1
	ld	@r1,r5
$1:
	pop	r14,@r15
	ret
end _wait3
end wait3_
