! st5.s - EMTEST step program 5: Stapel
! Loaded at cell 0 of segment 0.  Every bus cycle is listed in build.py (SPEC) and
! shown by EMTEST in step mode; keep both in step (build.py checks the lengths).
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  LDL RR14,#<<0>>%1FF0
  LD R1,#%1357
  PUSH @RR14,R1
  POP R2,@RR14
  MBIT
  JR MI,START
  MSET
DONE:
  JR DONE
  END
