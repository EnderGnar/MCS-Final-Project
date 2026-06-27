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

* ---- Task B: column-peripheral sizing (fin counts) -------------------
* Precharge (B.1): PMOS pulls bl/blb to VDD; equalizer same size.
.param NFIN_PC        = 2         $ precharge PMOS (Mp1, Mp2, Meq)

* Column mux 2:1 (B.2): transmission-gate pass devices; min size is fine.
.param NFIN_CM        = 1         $ colmux TG NMOS and PMOS

* Write driver (B.3): stacked NMOS AND-pulldown; each device in the stack.
* Effective pull-down strength ~NFIN_WD/2 fins; use 4 so net ~2 fins.
.param NFIN_WD        = 4         $ write-driver stacked NMOS fin count

* Sense amplifier (B.4): uses sram-flavor devices for best matching.
.param NFIN_SA_N      = 2         $ SA diff-pair NMOS fins
.param NFIN_SA_P      = 2         $ SA cross-coupled PMOS latch fins
.param NFIN_SA_EN     = 4         $ SA enable (tail) NMOS fins
.param NFIN_SA_PC     = 1         $ SA internal precharge PMOS fins

* Output latch (B.5): transmission-gate D-latch; min TG size.
.param NFIN_OL        = 1         $ output-latch TG NMOS and PMOS

* ---- Task C: row decoder + WL driver sizing (fin counts) -----------------
* 3-input NAND (nand3): PMOS parallel (1 fin each OK); NMOS series-stacked
* (2 fins each to recover drive strength lost from the 3-deep series stack).
.param NFIN_ND3_P     = 1         $ nand3 PMOS fins (parallel pull-up)
.param NFIN_ND3_N     = 2         $ nand3 NMOS fins (series-stacked, boosted)

* WL driver output stage: sized to drive C_WL = 30 fF within the WL-pulse
* window.  4 fins at ASAP7 gives Ron ~ 10 kohm; tau = 10k * 30f = 300 ps,
* comfortably within a 500 ps WL-enable window inside the 1 ns cycle.
.param NFIN_WLD_P     = 4         $ WL driver output PMOS fins
.param NFIN_WLD_N     = 4         $ WL driver output NMOS fins

* ---- Task D: control block gate sizing (fin counts) ----------------------
* 2-input NAND (nand2): 2-stack NMOS is milder than nand3; use 2 fins for speed.
.param NFIN_ND2_P     = 1         $ nand2 PMOS fins (parallel, 1 fin OK)
.param NFIN_ND2_N     = 2         $ nand2 NMOS fins (2-deep stack, boosted)

* ---- Task E: replica column (tracking / self-timed SAE) ------------------
* Replica BL cap: intentionally smaller than C_BL so the replica discharge
* completes in ~200-300 ps at TT, firing rep_done BEFORE the N_SAE=10-pair
* fixed delay chain (~300 ps) in control.sp.  Since the bitcell device is
* identical to the real array, the discharge rate scales with PVT, giving
* self-timed SAE that tracks process / voltage / temperature.
.param C_BL_REP       = 15f       $ replica bitline cap (< C_BL; scales ~3x faster)
"""
    C.write_file(os.path.join(C.PARAMS, "globals.inc"), txt, "gen_env")


def main():
    gen_models()
    gen_globals()


if __name__ == "__main__":
    main()
