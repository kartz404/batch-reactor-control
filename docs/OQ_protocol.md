# Operational Qualification (OQ) protocol

Three implementations are tested against the same acceptance criteria:

- **CODESYS runtime** (the PLC implementation): `codesys/src/*.st` built with 0 errors / 0 warnings and run on
  CODESYS Control Win V3 x64 in simulation mode by `codesys/run.ps1`. Each scenario is executed by `PRG_OQ` on the runtime;
  full values in [CODESYS_OQ_results.md](CODESYS_OQ_results.md).
- **Reference model**: `sim/run_oq.py` on the Python model ([OQ_results.md](OQ_results.md)).
- **SCL source (interpreter)**: the same scenarios run on `plc/*.scl` by `sim/scl_cross_check.py` ([SCL_cross_check.md](SCL_cross_check.md)).
  This is a software interpreter, not a TIA Portal compile; the SCL has not been run in PLCSIM
  (procedure kept in [PLCSIM_OQ_procedure.md](PLCSIM_OQ_procedure.md) for when a TIA Portal licence is available).

Faults (stuck valve, stuck heater, leak, sensor override) are injected through the plant model's fault fields
(`ST_Plant` in CODESYS), not by forcing controller variables.

| ID | Test | Method | Acceptance criterion | Reference model | SCL source (interpreter) | CODESYS runtime actual | Pass/Fail |
|----|------|--------|----------------------|-----------------|---------------|-----------|----|
| OQ-01 | Full automatic cycle | Pulse Start, let plant model run | FILL, HEAT, HOLD, DRAIN, IDLE; 1 batch; no alarms; peak temp 58-64 degC | Pass | Pass | Pass (1 batch, peak 59.92 degC, 220.3 s) | Pass |
| OQ-02 | Hold time | Time HOLD state | 29.5-30.5 s | Pass (30.0 s) | Pass | Pass (30.0 s) | Pass |
| OQ-03 | Start edge | Hold Start for whole batch | No second batch | Pass | Pass | Pass | Pass |
| OQ-04 | Interlocks | Log heater/agitator vs level | No violations | Pass | Pass | Pass | Pass |
| OQ-05 | Operator Stop | Stop during HEAT | IDLE, outputs off | Pass | Pass | Pass | Pass |
| OQ-06 | Emergency stop | Open ES-101 mid-fill, press Start, restore, Ack | Outputs off, Start ignored, needs Ack | Pass | Pass | Pass | Pass |
| OQ-07 | Fill timeout | Reduce inlet flow | A04, safe state, horn | Pass | Pass | Pass | Pass |
| OQ-08 | Heat timeout | Reduce heater power | A05, safe state | Pass | Pass | Pass | Pass |
| OQ-09 | Over-temperature | Heater stuck on | A03 at 75 degC | Pass | Pass | Pass (A03 at 75.43 degC) | Pass |
| OQ-10 | High-high level | Inlet stuck open | A02 at 95 % | Pass | Pass | Pass (A02 at 95.2 %) | Pass |
| OQ-11 | Drain timeout | Outlet blocked | A06 | Pass | Pass | Pass | Pass |
| OQ-12 | Low level while heating | Create leak in HEAT | A07, heater off | Pass | Pass | Pass | Pass |
| OQ-13 | Sensor fault | Force temp = -50 | A01, batch stops | Pass | Pass | Pass | Pass |
| OQ-14 | Reset logic | Ack while cause present, then after clearing | Refused, then accepted | Pass | Pass | Pass | Pass |
| OQ-15 | First-out | Two alarms in sequence | First-out keeps original cause | Pass | Pass | Pass | Pass |
| OQ-16 | PI anti-windup | Heater saturated for 500 s | Integrator bounded | Pass | Pass | Pass (integrator 0) | Pass |
| OQ-17 | E-stop during a fault | Force level 96 % (A02), open ES-101, restore, Ack; Ack again; clear level, Ack; force temp 80 | Back to FAULT with A02 kept, reset refused, then accepted; new first-out A03 | Pass | Pass | Pass | Pass |

Automated run (CODESYS): 2026-12-01, `codesys/run.ps1`, see CODESYS_OQ_results.md.

Executed by: kartz404 (automated run, `codesys/run.ps1`)  Date: 2026-12-01  Reviewed by: N/A – portfolio project, no independent review
