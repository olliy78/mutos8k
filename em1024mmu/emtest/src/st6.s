! st6.s - EMTEST step program 6: Schutzverletzung mit SEGT (braucht den Mapper)
! Loaded at cell 0 of segment 0.  Every bus cycle is listed in build.py (SPEC) and
! shown by EMTEST in step mode; keep both in step (build.py checks the lengths).
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  LDL RR14,#<<0>>%1FF0
  CLR R0
  LDCTL PSAPSEG,R0
  LD R0,#%0400
  LDCTL PSAPOFF,R0
  LD R2,#%4000               ! table window: program page 0 of segment 0 valid
  LD R3,#%0800
  LD R1,#%0001
  LD @RR2,R1
  LD R3,#%1000               ! data page 1 valid, writable: stack of the trap
  LD R1,#%0103
  LD @RR2,R1
  LD R3,#%2000               ! data page 2 of segment 0 invalid
  CLR R1
  LD @RR2,R1
  LD R0,#%0050               ! MAPEN, PROTEN
  SOUT %0000,R0
  LD R0,#%8000               ! normal mode
  LDCTL FCW,R0
  LD R5,<<0>>%2000           ! violation: V = 0
  JR START2
START2:
  JR START2

HANDLER:
  SIN R4,%0000
  CLR R0
  SOUT %0000,R0              ! MAPEN off first: data page 2 is still invalid
  LD <<0>>%2100,R4
  LD R3,#%0800               ! the program entry invalid again
  LD @RR2,R0
WAITR:
  MBIT
  JR MI,WAITR
  MSET
DONE:
  JR DONE

  ORG <<0>>%0400+%20
  DW %0000,%C000,%0000,HANDLER&%FFFF
  END
