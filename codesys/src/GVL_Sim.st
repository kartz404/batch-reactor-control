// Real-time simulation (PLC_PRG, 100 ms task) and HMI commands.
VAR_GLOBAL
    Plant      : ST_Plant;          // simulated vessel
    StartPb    : BOOL;              // HMI buttons (momentary)
    StopPb     : BOOL;
    AckPb      : BOOL;
    EStopOk    : BOOL := TRUE;      // simulated NC contact: TRUE = healthy
    LevelIn    : REAL;              // reading the controller sees this scan
    TempIn     : REAL;
    StateText  : STRING(10);        // for the HMI
    HeaterOn   : BOOL;              // for the HMI lamp (HeaterPct > 0)
    Alarm      : ARRAY[1..7] OF BOOL;   // for the HMI alarm lamps: Alarm[n] = bit n-1 of AlarmWord
END_VAR
