# Running the OQ tests in PLCSIM

These are the PLCSIM versions of the scenarios in `sim/oq_scenarios.py`. Record each result in the "PLCSIM actual"
column of [OQ_protocol.md](OQ_protocol.md). If PLCSIM and the Python model disagree, do not edit the expected result:
find out which side is wrong and write it down in the README.

## Set-up (once)
Build the project as described in [TIA_Portal_Setup.md](TIA_Portal_Setup.md), then create a watch table `WT_OQ` with:

| Group | Tags |
|-------|------|
| Commands | `"DB_Hmi".StartPb`, `.StopPb`, `.AckPb`, `.EStopOk` |
| Controller | `"iDB_Reactor".State`, `.AlarmWord` (hex), `.FirstOut`, `.BatchCount`, `.VIn`, `.VOut`, `.Agitator`, `.HeaterPct`, `.Horn`, `.integ`, `.THeatMax` |
| Plant | `"DB_Plant".Plant.Level`, `.Temp`, `.QIn`, `.QOut`, `.Leak`, `.HeaterKw`, `.VInStuckOpen`, `.HeaterStuckOn`, `.LevelOverrideEn`, `.LevelOverride`, `.TempOverrideEn`, `.TempOverride` |
| Test log | `"DB_Plant".PeakTemp`, `.HoldSeconds`, `.HeaterViol`, `.AgitViol` |

**Reset between tests:** switch PLCSIM to STOP and back to RUN. All DBs are non-retain, so the controller, the plant and the test log return to their start values.

**Pulse** means: modify the bit to TRUE, then back to FALSE. The FB only reacts to the rising edge, so how long it stays TRUE does not matter.

PLCSIM runs in real time: a full nominal batch takes about 220 s (the reference model run in `OQ_results.md`).

State values: 0 IDLE, 10 FILL, 20 HEAT, 30 HOLD, 40 DRAIN, 90 FAULT, 99 ESTOP. AlarmWord bit n-1 = alarm An.

## Tests

| ID | Before Start | Steps | Pass when |
|----|--------------|-------|-----------|
| OQ-01 | nothing | Pulse Start. Watch State until it is back at 0 | State went 10, 20, 30, 40, 0; BatchCount = 1; AlarmWord = 0; Level <= 5.5; PeakTemp 58-64 |
| OQ-02 | nothing | Pulse Start and let the batch finish | HoldSeconds 29.5-30.5 |
| OQ-03 | nothing | Set StartPb TRUE and leave it TRUE. After the batch ends, wait 30 s, then set it FALSE | BatchCount = 1 and State = 0 |
| OQ-04 | nothing | Pulse Start and let the batch finish | HeaterViol = 0 and AgitViol = 0 |
| OQ-05 | nothing | Pulse Start. When State = 20, wait 10 s, pulse Stop | State = 0; VIn, VOut, Agitator FALSE; HeaterPct = 0 |
| OQ-06 | nothing | Pulse Start, wait 30 s, set EStopOk FALSE. Set StartPb TRUE for 5 s, then FALSE. Set EStopOk TRUE, wait 2 s. Pulse Ack | State 99 with all outputs off while E-stop open; still 99 after Start and after release; 0 after Ack |
| OQ-07 | QIn = 0.2 | Pulse Start, wait for State = 90 (about 120 s) | FirstOut = 4; all outputs off; Horn TRUE |
| OQ-08 | HeaterKw = 5.0 | Pulse Start, wait for State = 90 | FirstOut = 5; outputs off; Horn TRUE |
| OQ-09 | HeaterStuckOn = TRUE | Pulse Start, wait for State = 90 | FirstOut = 3; controller outputs off; Horn TRUE |
| OQ-10 | VInStuckOpen = TRUE | Pulse Start, wait for State = 90 | FirstOut = 2; outputs off; Horn TRUE |
| OQ-11 | QOut = 0.0 | Pulse Start, wait for State = 90 (DRAIN + 120 s) | FirstOut = 6; outputs off; Horn TRUE |
| OQ-12 | nothing | Pulse Start. When State = 20, set Leak = 0.8. Wait for State = 90 | FirstOut = 7; HeaterPct = 0; outputs off; Horn TRUE |
| OQ-13 | nothing | Pulse Start, wait 20 s. Set TempOverride = -50, then TempOverrideEn = TRUE | Within one second State = 90, FirstOut = 1, VIn FALSE, HeaterPct = 0 |
| OQ-14 | HeaterStuckOn = TRUE | Pulse Start, wait for State = 90. Set HeaterStuckOn FALSE, set Plant.Temp = 90, pulse Ack. Wait until Plant.Temp < 70, pulse Ack | State still 90 after the first Ack; after the second Ack State = 0, AlarmWord = 0, FirstOut = 0 |
| OQ-15 | LevelOverride = 96, TempOverride = 80 | Without pressing Start: set LevelOverrideEn TRUE. Then set TempOverrideEn TRUE | After step 1 FirstOut = 2. At the end FirstOut = 2 and AlarmWord = 16#0000_0006 |
| OQ-16 | HeaterKw = 5.0, THeatMax = 1.0E6 | Pulse Start, wait 500 s | `integ` < 500 |
| OQ-17 | LevelOverride = 96, TempOverride = 80 | Set LevelOverrideEn TRUE (State 90, FirstOut 2). Set EStopOk FALSE, then TRUE, pulse Ack (expect 90, FirstOut 2). Pulse Ack again (expect still 90). Set LevelOverrideEn FALSE, pulse Ack (expect 0, AlarmWord 0). Set TempOverrideEn TRUE | All the expected values in the steps; final FirstOut = 3 |

Note on OQ-15: the Python test applies both readings in two consecutive scans. In PLCSIM the two modifications are seconds
apart, so the controller is already in FAULT when the over-temperature arrives. That is the case the test is about
(a later alarm must not replace the first-out), so the result is comparable.
