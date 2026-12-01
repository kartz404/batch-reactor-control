# OQ results - CODESYS runtime

Run date: 2026-12-01  |  CODESYS V3.5 SP22 Patch 4  |  Device: CODESYS Control Win V3 x64 3.5.22.40, simulation mode

Source: `codesys/src/*.st`, built and run headless by `codesys/run.ps1` (`build_and_test.py` inside CODESYS).
Each scenario runs in `PRG_OQ` on the runtime, scan by scan with CycleTime 0.1 s, faster than real time;
see `codesys/src/PRG_OQ.st` for the exact steps, which mirror `sim/oq_scenarios.py`.

**Build: 0 errors, 0 warnings.**  
**Result: 17 of 17 OQ scenarios passed on the CODESYS runtime.**

Real-time check (MainTask 100 ms, PLC_PRG): 5 s after Start, state=10.0, level=5.90 %, inlet valve=TRUE.

| ID | Test | Expected | Actual (CODESYS) | Result |
|----|------|----------|------------------|--------|
| OQ-01 | Complete automatic batch cycle (fill, heat, hold, drain) | Sequence FILL>HEAT>HOLD>DRAIN>IDLE, 1 batch, no alarms, level <=5%, peak temp 58-64 degC | ok=1, batches=1, alarm word=0, level %=4.95, peak degC=59.92, t s=220.30 | PASS |
| OQ-02 | Hold step lasts the configured hold time (30 s) | 29.5 s <= hold <= 30.5 s | hold s=30 | PASS |
| OQ-03 | Start is edge-triggered: holding Start does not begin a second batch | batch count stays 1, state IDLE after 30 s | batches=1, state=0 | PASS |
| OQ-04 | Heater only runs with level >=20%, agitator only with level >=15% | 0 scans violating either interlock | heater violations=0, agitator violations=0 | PASS |
| OQ-05 | Operator Stop during heating gives a controlled stop to IDLE | state IDLE, valves/agitator/heater all off | state=0, heater %=0, agitator=0 | PASS |
| OQ-06 | Emergency stop drops all outputs; restart needs E-stop healthy AND operator reset | ESTOP with all outputs off, Start ignored, stays ESTOP until Ack, then IDLE | in_estop=1, start_ignored=1, held_until_ack=1, final state=0 | PASS |
| OQ-07 | Fill timeout (inlet flow blocked) raises alarm A04 and drives outputs safe | FAULT, first-out = A04, all outputs off, horn on | state=90, first_out=4, safe=1, t s=120.20, temp degC=20, level %=24.02 | PASS |
| OQ-08 | Heat-up timeout (heater degraded) raises alarm A05 | FAULT, first-out = A05, outputs safe | state=90, first_out=5, safe=1, t s=380.20, temp degC=29.88, level %=80.10 | PASS |
| OQ-09 | Over-temperature (heater stuck on) raises alarm A03 at 75 degC | FAULT, first-out = A03, controller outputs off | state=90, first_out=3, safe=1, t s=16.70, temp degC=75.43, level %=16.60 | PASS |
| OQ-10 | High-high level (inlet valve stuck open) raises alarm A02 at 95% | FAULT, first-out = A02, outputs safe | state=90, first_out=2, safe=1, t s=95.20, temp degC=33.67, level %=95.20 | PASS |
| OQ-11 | Drain timeout (outlet blocked) raises alarm A06 | FAULT, first-out = A06, outputs safe | state=90, first_out=6, safe=1, t s=290.30, temp degC=47.84, level %=80.10 | PASS |
| OQ-12 | Low level while heating (leak) raises alarm A07 (dry-fire protection) | FAULT, first-out = A07, heater off | state=90, first_out=7, level %=19.86, safe=1 | PASS |
| OQ-13 | Implausible sensor reading (-50 degC) raises alarm A01 and stops the batch | FAULT, first-out = A01, outputs off | state=90, first_out=1 | PASS |
| OQ-14 | Alarm reset is refused while the cause is still present and accepted once cleared | FAULT after early Ack, IDLE and alarm word 0 after second Ack | blocked=1, state=0, alarm word=0 | PASS |
| OQ-15 | First-out indication keeps the original cause when later alarms follow | first-out stays A02, alarm word has A02 and A03 latched | first_out=2, alarm word=6 | PASS |
| OQ-16 | PI integrator does not wind up while the heater is saturated | integrator stays bounded (< 500) | integrator=0 | PASS |
| OQ-17 | E-stop during a fault does not clear latched alarms or first-out | Ack after E-stop returns to FAULT (A02 kept), reset refused while cause present, next fault first-out A03 | back_to_fault=1, refused=1, first_out after new fault=3 | PASS |

Not covered: real I/O, real-time jitter, and a physical vessel. The plant is the same simplified model as `sim/plant.py`.
