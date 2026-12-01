# Batch Reactor Control: Siemens SCL sequence with validation documents

A fill, heat, hold and drain batch sequence for a single jacketed vessel, written as a Siemens SCL function block
and supported by GMP-style documents: user requirements, functional specification, and an operational qualification
(OQ) protocol with traceability from requirement to test.

**Status:** control logic tested against a simulated plant. 17/17 OQ scenarios pass on the Python reference model
([OQ_results.md](docs/OQ_results.md)) and 17/17 pass on the SCL source itself, run by a small SCL interpreter written for this repo
([SCL_cross_check.md](docs/SCL_cross_check.md)). The SCL is **not yet compiled or run in TIA Portal / PLCSIM**: see
[docs/TIA_Portal_Setup.md](docs/TIA_Portal_Setup.md). Update this line once that has been done.

![Demo batch](docs/demo_batch.gif)

*One nominal batch, generated from the SCL blocks (OB30, FB, plant FC) run in the software interpreter. Not a PLCSIM or WinCC recording.*

![Nominal batch](docs/nominal_batch.png)

## What it does
- Seven-state sequence: IDLE, FILL, HEAT, HOLD, DRAIN, FAULT, ESTOP
- PI temperature control (60 degC) with conditional anti-windup
- Equipment interlocks applied last, so no state can bypass them (heater needs level >= 20 % and agitator running)
- Seven latched alarms with first-out, fail-safe outputs, horn, and a reset that is refused while the cause is present
- Hard-wired E-stop contact handled above everything else; restart needs release plus operator reset
- Edge-detected Start and Acknowledge inputs

## Repository layout
| Path | Contents |
|------|----------|
| `plc/FB_BatchReactor.scl` | Siemens SCL function block (call from a 100 ms cyclic OB) |
| `plc/FC_PlantModel.scl`, `plc/UDT_Plant.udt`, `plc/DB_Sim.db`, `plc/OB30_Cyclic100ms.scl` | PLCSIM test set-up: vessel model (same equations as `sim/plant.py`), data blocks, and the 100 ms OB that runs controller then plant |
| `sim/controller.py`, `sim/plant.py` | Python reference model of the controller and a simple vessel model |
| `sim/oq_scenarios.py`, `sim/run_oq.py` | 17 OQ scenarios and the results/plot generator |
| `sim/scl_interp.py`, `sim/scl_cross_check.py` | Interpreter for the SCL subset used in `plc/`, and the run of all OQ scenarios on the SCL source |
| `sim/make_demo_gif.py` | Builds `docs/demo_batch.gif` from the SCL run |
| `tests/test_oq.py`, `tests/test_scl_cross_check.py` | pytest: scenarios on the Python model, and on the SCL source |
| `docs/URS.md`, `docs/FS.md` | Requirements and functional specification with traceability |
| `docs/OQ_protocol.md`, `docs/OQ_results.md` | Test protocol (PLCSIM column to complete) and reference-model results |
| `docs/PLCSIM_OQ_procedure.md` | Watch-table steps for running each OQ test in PLCSIM |
| `docs/INTERVIEW_NOTES.md` | Short explanations of the design decisions |

## Run the tests
```
pip install pytest matplotlib numpy
python sim/run_oq.py           # writes docs/OQ_results.md and docs/nominal_batch.png
python sim/scl_cross_check.py  # runs the scenarios on plc/*.scl, writes docs/SCL_cross_check.md
pytest -q tests                # 37 passed (17 Python model + 20 SCL source)
```

## Notes on design choices
- **Test-first:** the logic was exercised against failure cases (blocked inlet, stuck valve, stuck heater, leak, bad sensor)
  before being ported to SCL. Running the tests also exposed a tuning problem (6.8 degC overshoot with the first gains), fixed by
  retuning the PI before the numbers above were recorded.
- **Interlocks last:** applying them after the sequence means a future edit to one state cannot accidentally switch the heater on dry.
- **E-stop during a fault:** an early version returned to IDLE on the E-stop reset and kept a stale alarm word, so the next fault
  showed the wrong first-out. Reset from ESTOP now returns to FAULT while alarms are latched (OQ-17).
- **Why an SCL interpreter:** the Python model is a hand translation of the SCL, so a translation slip would go unnoticed.
  `sim/scl_interp.py` executes the `.scl` files directly (REAL as 32-bit float, like the CPU), and the same scenarios are run on it.
  The nominal batch matches the Python model scan for scan (largest temperature difference 0.0002 degC, from float32 rounding).
  It is not a Siemens compiler: it does not check TIA Portal's type rules, so a real compile is still needed.
- **Testing the tests:** planting bugs in the SCL showed OQ-14 missed a reset that ignores the cause (the controller re-faults one
  scan later). OQ-14 now checks every scan of the Ack pulse. Weakening the heater interlock threshold is caught by no test, because
  the sequence never asks for heat below 20 %: the interlock is a backstop that black-box tests cannot reach; it is checked by review.
- **Simplified plant:** the vessel is a first-order model for logic testing, not a validated process model.
