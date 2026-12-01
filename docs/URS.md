# User Requirement Specification (URS)

**System:** Batch heating reactor control (single vessel, pilot scale)  **Version:** 0.1

| ID | Requirement | Priority |
|----|-------------|----------|
| URS-01 | The system shall run a complete batch automatically: fill, heat to setpoint, hold, drain. | Must |
| URS-02 | The batch shall be started by an operator Start command and shall not restart itself. | Must |
| URS-03 | The vessel shall be filled to 80 % level, heated to 60 degC (+/- 2 degC band), held for 30 s and drained to 5 % level. | Must |
| URS-04 | The heater shall never run unless the level is at least 20 % and the agitator is running. | Must |
| URS-05 | The agitator shall only run when the level is at least 15 %. | Must |
| URS-06 | An emergency stop shall switch off all outputs and shall need an operator reset after the E-stop is released. | Must |
| URS-07 | An operator Stop shall bring the batch to a controlled stop with all outputs off. | Must |
| URS-08 | The system shall detect and latch these alarms: sensor fault, high-high level, over-temperature, fill timeout, heat-up timeout, drain timeout, low level while heating. | Must |
| URS-09 | On any alarm the system shall go to a safe state (valves closed, heater and agitator off) and sound a horn. | Must |
| URS-10 | The first alarm of a fault shall be recorded (first-out). | Should |
| URS-11 | An alarm shall be resettable only after the cause has cleared and the operator has acknowledged it. | Must |
| URS-12 | The system shall count completed batches. | Should |
| URS-13 | Control logic shall be documented and tested before use (this repository). | Must |
