"""Generate testbenches.

Task 0 portion: a transient TB exercising one input_buffer with Trf = 50 ps,
checking rail-to-rail output and propagation delay.  Later tasks add the
array / column / full-chip testbenches.

Run from the project root:  hspice sim/tb_input_buffer.sp
"""

import os
import common as C


def gen_tb_input_buffer():
    txt = """\
* tb_input_buffer -- verify the mandated minimum input buffer.
* 50 ps edges in; expect clean rail-to-rail out and a small, sane delay.

.include 'models/models.inc'
.include 'params/globals.inc'
.include 'cells/inv.sp'
.include 'cells/input_buffer.sp'

* --- supplies ---
Vvdd vdd 0 DC VDD
Vvss vss 0 DC 0

* --- stimulus: one period of a 50 ps-edge square wave ---
Vin in 0 PULSE(0 VDD 100p Trf Trf 400p Tcycle)

* --- DUT + realistic small fanout load ---
Xbuf in out vdd vss input_buffer
Cload out 0 1f

.tran 1p 3n

* swing: vmax should reach ~VDD, vmin ~0 (rail-to-rail)
.measure tran vout_max MAX v(out)
.measure tran vout_min MIN v(out)
* propagation delay (buffer is non-inverting: in rise -> out rise)
.measure tran tpd_rise TRIG v(in)  VAL='VDD/2' RISE=1
+                      TARG v(out) VAL='VDD/2' RISE=1
.measure tran tpd_fall TRIG v(in)  VAL='VDD/2' FALL=1
+                      TARG v(out) VAL='VDD/2' FALL=1
* output edge rates
.measure tran tr_out TRIG v(out) VAL='0.1*VDD' RISE=1 TARG v(out) VAL='0.9*VDD' RISE=1
.measure tran tf_out TRIG v(out) VAL='0.9*VDD' FALL=1 TARG v(out) VAL='0.1*VDD' FALL=1

.option post=2 nomod
.end
"""
    C.write_file(os.path.join(C.SIM, "tb_input_buffer.sp"), txt, "gen_tb")


def main():
    gen_tb_input_buffer()


if __name__ == "__main__":
    main()
