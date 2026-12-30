! clk.s - U8001 side of the clock measurement (EMTEST stage 6).  A fixed loop, then
! hand the bus back (MSET) as soon as the U880 asks for it; the U880 counts meanwhile.
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0008
  ORG <<0>>%0008
  CLR R1                     ! 65536 passes
CL1:
  DJNZ R1,CL1
CL2:
  MBIT
  JR MI,CL2
  MSET
CL3:
  JR CL3
  END
