# SCL cross-check - OQ scenarios run on the SCL source

Run date: 2026-12-01  |  Scan time 100 ms  |  Target: plc/*.scl executed by sim/scl_interp.py (REAL = 32-bit float)

> **What this is:** the same OQ scenarios as `OQ_results.md`, but the controller and plant are the SCL blocks
> (`FB_BatchReactor`, `FC_PlantModel`) run by a small interpreter written for this repo. It shows the SCL text
> behaves like the Python reference model. **It is not a TIA Portal compile and not a PLCSIM run**: Siemens type
> checking, instruction signatures and the real CPU have not been exercised. See `TIA_Portal_Setup.md`.

**Result: 17 of 17 scenarios passed on the SCL source.**

Default values, SCL vs Python: identical

Nominal batch, SCL vs Python, scan by scan: 2203 vs 2203 scans, 0 scans with a different state, max difference level 0.0011 %, temperature 0.0002 degC, heater 0.0009 %.

Full batch through OB30 + DB_Plant/DB_Hmi/iDB_Reactor: PASS ({'seconds': 220.5, 'state': 0, 'batches': 1, 'alarm_word': 0, 'peak_temp': 59.92, 'hold_s': 30.0, 'heater_viol': 0, 'agit_viol': 0, 'level': 4.95})

| ID | Test | Expected | Actual (SCL) | Result |
|----|------|----------|--------------|--------|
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
