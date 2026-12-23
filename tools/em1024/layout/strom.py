"""Supply currents in A for the estimate of the voltage drop.  ASSUMED values, not taken from data sheets."""


def cur(board, ref):
    if ref[0] == "F":
        return 0.5                                      # drive behind the fuse: CF card or 2.5 inch disk
    t = board.parts[ref].typ.name.upper()
    return 0.30 if "8001" in t else 0.09 if "GAL" in t else 0.10 if "855" in t else 0.05 if "SRAM" in t or "AS6C" in t else 0.01
