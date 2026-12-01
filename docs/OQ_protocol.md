# Operational Qualification (OQ) protocol

Run each test against the SCL block in PLCSIM, fill in the "PLCSIM actual" column, then sign.
Step-by-step PLCSIM instructions for each test are in [PLCSIM_OQ_procedure.md](PLCSIM_OQ_procedure.md).
The "Reference model" column is the result from sim/run_oq.py (see OQ_results.md). The "SCL source (interpreter)" column is the
same scenarios run on plc/*.scl by sim/scl_cross_check.py (see SCL_cross_check.md); that is not a TIA Portal compile, so the PLCSIM column is still required.

How to inject faults in PLCSIM: use a watch table, force the level/temperature inputs for the plant values, and
simulate the stuck valve or heater by overriding the plant model block (or by forcing the scaled inputs).

| ID | Test | Method | Acceptance criterion | Reference model | SCL source (interpreter) | PLCSIM actual | Pass/Fail |
|----|------|--------|----------------------|-----------------|---------------|-----------|----|
| OQ-01 | Full automatic cycle | Pulse Start, let plant model run | FILL, HEAT, HOLD, DRAIN, IDLE; 1 batch; no alarms; peak temp 58-64 degC | Pass | Pass | | |
| OQ-02 | Hold time | Time HOLD state | 29.5-30.5 s | Pass (30.0 s) | Pass | | |
| OQ-03 | Start edge | Hold Start for whole batch | No second batch | Pass | Pass | | |
| OQ-04 | Interlocks | Log heater/agitator vs level | No violations | Pass | Pass | | |
| OQ-05 | Operator Stop | Stop during HEAT | IDLE, outputs off | Pass | Pass | | |
| OQ-06 | Emergency stop | Open ES-101 mid-fill, press Start, restore, Ack | Outputs off, Start ignored, needs Ack | Pass | Pass | | |
| OQ-07 | Fill timeout | Reduce inlet flow | A04, safe state, horn | Pass | Pass | | |
| OQ-08 | Heat timeout | Reduce heater power | A05, safe state | Pass | Pass | | |
| OQ-09 | Over-temperature | Heater stuck on | A03 at 75 degC | Pass | Pass | | |
| OQ-10 | High-high level | Inlet stuck open | A02 at 95 % | Pass | Pass | | |
| OQ-11 | Drain timeout | Outlet blocked | A06 | Pass | Pass | | |
| OQ-12 | Low level while heating | Create leak in HEAT | A07, heater off | Pass | Pass | | |
| OQ-13 | Sensor fault | Force temp = -50 | A01, batch stops | Pass | Pass | | |
| OQ-14 | Reset logic | Ack while cause present, then after clearing | Refused, then accepted | Pass | Pass | | |
| OQ-15 | First-out | Two alarms in sequence | First-out keeps original cause | Pass | Pass | | |
| OQ-16 | PI anti-windup | Heater saturated for 500 s | Integrator bounded | Pass | Pass | | |
| OQ-17 | E-stop during a fault | Force level 96 % (A02), open ES-101, restore, Ack; Ack again; clear level, Ack; force temp 80 | Back to FAULT with A02 kept, reset refused, then accepted; new first-out A03 | Pass | Pass | | |

Executed by: ______________  Date: ______________  Reviewed by: ______________
