// Test rig for one OQ scenario: the operator commands that persist between scans
// (like the Rig class in sim/oq_scenarios.py) and the measurements the tests check.
TYPE ST_Rig :
STRUCT
    // ---- operator commands, held until changed ----
    Start       : BOOL;
    Stop        : BOOL;
    Ack         : BOOL;
    EStopOk     : BOOL := TRUE;
    // ---- log ----
    N           : DINT;                    // scans executed (time = N * 0.1 s)
    PeakTemp    : REAL;                    // highest plant temperature
    HeaterViol  : DINT;                    // scans with heater on and level reading < 20 %
    AgitViol    : DINT;                    // scans with agitator on and level reading < 15 %
    LastState   : INT;                     // state after the previous scan
    Seq         : ARRAY[1..10] OF INT;     // state changes, in order
    SeqLen      : INT;
END_STRUCT
END_TYPE
