# OQ results - reference model run

Run date: 2026-12-01  |  Scan time 100 ms  |  Target: sim/controller.py (reference model of plc/FB_BatchReactor.scl)

**Result: 17 of 17 scenarios passed.**

| ID | Test | Expected | Actual | Result |
|----|------|----------|--------|--------|
| OQ-01 | Complete automatic batch cycle (fill, heat, hold, drain) | Sequence FILL>HEAT>HOLD>DRAIN>IDLE, 1 batch, no alarms, level <=5%, peak temp 58-64 degC | ok=True, batches=1, alarms=0, level=4.9%, peak=59.9 degC, t=220s | PASS |
| OQ-02 | Hold step lasts the configured hold time (30 s) | 29.5 s <= hold <= 30.5 s | hold = 30.0 s | PASS |
| OQ-03 | Start is edge-triggered: holding Start does not begin a second batch | batch count stays 1, state IDLE after 30 s | batches=1, state=0 | PASS |
| OQ-04 | Heater only runs with level >=20%, agitator only with level >=15% | 0 scans violating either interlock | heater violations=0, agitator violations=0 | PASS |
| OQ-05 | Operator Stop during heating gives a controlled stop to IDLE | state IDLE, valves/agitator/heater all off | state=0, heater=0.0, agit=False | PASS |
| OQ-06 | Emergency stop drops all outputs; restart needs E-stop healthy AND operator reset | ESTOP with all outputs off, Start ignored, stays ESTOP until Ack, then IDLE | in_estop=True, start_ignored=True, held_until_ack=True, final=0 | PASS |
| OQ-07 | Fill timeout (inlet flow blocked) raises alarm A04 and drives outputs safe | FAULT, first-out = A04, all outputs off, horn on | state=90, first_out=4, safe=True, t=120s | PASS |
| OQ-08 | Heat-up timeout (heater degraded) raises alarm A05 | FAULT, first-out = A05, outputs safe | state=90, first_out=5, safe=True | PASS |
| OQ-09 | Over-temperature (heater stuck on) raises alarm A03 at 75 degC | FAULT, first-out = A03, controller outputs off | state=90, first_out=3, temp=75.4, safe=True | PASS |
| OQ-10 | High-high level (inlet valve stuck open) raises alarm A02 at 95% | FAULT, first-out = A02, outputs safe | state=90, first_out=2, level=95.2, safe=True | PASS |
| OQ-11 | Drain timeout (outlet blocked) raises alarm A06 | FAULT, first-out = A06, outputs safe | state=90, first_out=6, safe=True | PASS |
| OQ-12 | Low level while heating (leak) raises alarm A07 (dry-fire protection) | FAULT, first-out = A07, heater off | state=90, first_out=7, level=19.9, safe=True | PASS |
| OQ-13 | Implausible sensor reading (-50 degC) raises alarm A01 and stops the batch | FAULT, first-out = A01, outputs off | state=90, first_out=1 | PASS |
| OQ-14 | Alarm reset is refused while the cause is still present and accepted once cleared | FAULT after early Ack, IDLE and alarm word 0 after second Ack | blocked=True, state=0, alarms=0 | PASS |
| OQ-15 | First-out indication keeps the original cause when later alarms follow | first-out stays A02, alarm word has A02 and A03 latched | first_out=2, alarm_word=0b0000110 | PASS |
| OQ-16 | PI integrator does not wind up while the heater is saturated | integrator stays bounded (< 500) | integrator = 0.0 | PASS |
| OQ-17 | E-stop during a fault does not clear latched alarms or first-out | Ack after E-stop returns to FAULT (A02 kept), reset refused while cause present, next fault first-out A03 | back_to_fault=True, refused=True, cleared=True, new_first_out=3 | PASS |

These results are from the Python reference model. The same table must be repeated against the SCL block in PLCSIM (see docs/TIA_Portal_Setup.md); the 'PLCSIM actual' column in docs/OQ_protocol.md is left for that run.
