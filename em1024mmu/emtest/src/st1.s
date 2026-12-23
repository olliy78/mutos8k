! st1.s - EMTEST step program 1: Reset und Befehlsholen
! Loaded at cell 0 of segment 0.  Every bus cycle is listed in build.py (SPEC) and
! shown by EMTEST in step mode; keep both in step (build.py checks the lengths).
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  NOP
  LD R1,#%1234
  LD <<0>>%2000,R1
  LD R2,<<0>>%2000
  MBIT
  JR MI,START
  MSET
DONE:
  JR DONE
  END
