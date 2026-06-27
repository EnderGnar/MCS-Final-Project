"""Generate models/models.inc and params/globals.inc.

models.inc  -- the single USER-SUPPLIED model include (ASAP7 7 nm FinFET).
globals.inc -- every sizing/timing .param, so PVT/sizing sweeps touch one file.
"""

import os
import common as C


def gen_models():
    txt = f"""\
* ==================================================================
* models.inc -- USER-SUPPLIED 7 nm FinFET (ASAP7 v1p6) model include.
*
* ASAP7 ships raw BSIM-CMG (.model level=72) cards, one deck per process
* corner, so the PVT corner is selected by swapping the *file* below
* (TT -> SS -> FF), not a .lib section name.  PVT task (task-P) overrides
* this include from the testbench.
* ==================================================================
.include '{C.PDK_MODEL_FILE}'      $ TT (typical); swap _SS / _FF per corner
"""
    C.write_file(os.path.join(C.MODELS, "models.inc"), txt, "gen_env")


def gen_globals():
    txt = """\
* ==================================================================
* globals.inc -- global parameters (sizing in FIN COUNTS, timing).
* All sweepable knobs live here; nothing else hard-codes a number.
* ==================================================================

* ---- supply & timing -------------------------------------------------
.param VDD            = 0.7       $ ASAP7 nominal supply (V)
.param Tcycle         = 1n        $ 1 GHz target (cycle <= 1 ns)
.param Trf            = 50p       $ input rise/fall time (spec)

* ---- write-enable polarity (decision #3) -----------------------------
.param WEN_ACTIVE_LOW = 0         $ 0 => WEN=1 is WRITE, WEN=0 is READ

* ---- FinFET geometry (ASAP7 convention) ------------------------------
.param FIN_PITCH      = 27n       $ fin pitch; W = nfin * FIN_PITCH
.param Lg             = 20n       $ drawn gate length (matches ASAP7 cells)

* ---- device sizing in FIN COUNTS -------------------------------------
* Minimum inverter / buffer.  ASAP7 PMOS is close to NMOS strength, so a
* 1:1 fin ratio gives a near-balanced minimum-size gate.
.param NFIN_INV_N     = 1         $ inverter NMOS fins
.param NFIN_INV_P     = 1         $ inverter PMOS fins

* 6T bitcell ratios (Task A): pull-down strongest, pass-gate medium,
* pull-up weakest.  Quantized in fins; refined for SNM/writability in Task A.
.param NFIN_PD        = 2         $ pull-down (driver)  -- strongest
.param NFIN_PG        = 1         $ pass-gate (access)  -- medium
.param NFIN_PU        = 1         $ pull-up (load)      -- weakest

* ---- estimated parasitics for post-sim-style loading -----------------
.param C_WL           = 30f       $ per-wordline cap (refine via extraction)
.param C_BL           = 50f       $ per-bitline cap  (refine via extraction)
"""
    C.write_file(os.path.join(C.PARAMS, "globals.inc"), txt, "gen_env")


def main():
    gen_models()
    gen_globals()


if __name__ == "__main__":
    main()
