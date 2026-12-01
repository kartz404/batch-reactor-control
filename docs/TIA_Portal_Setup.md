# Loading the blocks into TIA Portal and PLCSIM

The SCL sources were written to mirror the Python reference model, but they have **not yet been compiled** in TIA Portal.
Do these steps and record the outcome; fix any compile messages before claiming the code as verified.

## Files
| File | Block | Purpose |
|------|-------|---------|
| `plc/UDT_Plant.udt` | PLC data type `UDT_Plant` | Simulated vessel state, parameters and fault switches |
| `plc/FB_BatchReactor.scl` | FB `FB_BatchReactor` | The controller (the code under test) |
| `plc/FC_PlantModel.scl` | FC `FC_PlantModel` | Vessel model, same equations as `sim/plant.py` |
| `plc/DB_Sim.db` | `DB_Plant`, `DB_Hmi`, `iDB_Reactor` | Plant data and test log, operator commands, FB instance |
| `plc/OB30_Cyclic100ms.scl` | OB30 | Every 100 ms: readings, controller scan, plant step, test log |

Only `FB_BatchReactor` would go to a real plant. Everything else is test equipment for PLCSIM.

## Steps
1. Install TIA Portal (the free trial is fine) with PLCSIM, V17 or later. Create a project with an S7-1500 CPU (or S7-1200 with PLCSIM V17+).
2. Under the CPU, open **External source files**, **Add new external file**, and add the five files above.
   Right-click each one and **Generate blocks from source**, in this order:
   `UDT_Plant.udt`, `FB_BatchReactor.scl`, `FC_PlantModel.scl`, `DB_Sim.db`, `OB30_Cyclic100ms.scl`.
   (The DBs need the UDT and the FB to exist first.)
   If OB30 is not created as a cyclic interrupt, add it by hand (Add new block, Organization block, Cyclic interrupt, number 30, language SCL)
   and paste the code between `BEGIN` and `END_ORGANIZATION_BLOCK`.
3. In the OB30 properties set **Cycle time = 100000 us (100 ms)**. `CycleTime := 0.1` in the OB code must match this.
4. Compile (Ctrl+B on the CPU). Expected: 0 errors. Note any warnings.
   Already changed before the first compile: the `SHL` shift count now uses an explicit `INT_TO_UINT`, because `N` is an unsigned input.
   If a message still appears, check the `{ S7_Optimized_Access }` attribute line, the `VAR CONSTANT` section (local constants are
   written with `#`), and the `Array[1..7] of Bool`. Fix the SCL, and if the fix changes behaviour, change `sim/controller.py` to match
   and re-run `pytest -q tests`.
5. Start PLCSIM, download, put the CPU in RUN, and run the tests in [PLCSIM_OQ_procedure.md](PLCSIM_OQ_procedure.md),
   filling in the "PLCSIM actual" column of [OQ_protocol.md](OQ_protocol.md).
6. Build a WinCC screen with: level and temperature bars, valve and agitator status, heater %, state text, alarm list, Start/Stop/Ack buttons
   (buttons write `DB_Hmi`; use "set bit while key pressed" so they act as momentary push buttons).
7. Take screenshots of the compile result, the watch table during a batch, and the HMI screen. Add them to `docs/` and update the README status line.
