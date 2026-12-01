// =============================================================================
// FB_BatchReactor - batch heating sequence for a single jacketed vessel
// IEC 61131-3 Structured Text for CODESYS V3.5. Port of plc/FB_BatchReactor.scl and
// behavioural twin of sim/controller.py. Call once per scan from a 100 ms task.
// Differences from the SCL are syntax only: no '#' prefix on locals, IEC literals
// (16#0 instead of DW#16#0) and positional calls to SHL / LIMIT.
// =============================================================================
FUNCTION_BLOCK FB_BatchReactor
VAR_INPUT
    StartPb       : BOOL;           // momentary push button (edge detected)
    StopPb        : BOOL;           // momentary push button (controlled stop)
    EStopOk       : BOOL;           // hard-wired NC contact: TRUE = healthy
    AckPb         : BOOL;           // alarm / E-stop reset (edge detected)
    Level         : REAL;           // % scaled, 0..100
    Temp          : REAL;           // degC scaled
    CycleTime     : REAL := 0.1;    // s, must equal the task cycle time
    // ---- parameters (HMI-adjustable in a real project) ----
    LvlFillTarget : REAL := 80.0;
    LvlDrainLow   : REAL := 5.0;
    LvlMinHeat    : REAL := 20.0;
    LvlMinAgit    : REAL := 15.0;
    LvlHH         : REAL := 95.0;
    TempSp        : REAL := 60.0;
    TempBand      : REAL := 2.0;
    TempHi        : REAL := 75.0;
    HoldTime      : REAL := 30.0;
    TFillMax      : REAL := 120.0;
    THeatMax      : REAL := 300.0;
    TDrainMax     : REAL := 120.0;
    Kp            : REAL := 6.0;
    Ki            : REAL := 0.05;
END_VAR
VAR_OUTPUT
    VIn           : BOOL;           // inlet valve
    VOut          : BOOL;           // outlet valve
    Agitator      : BOOL;
    HeaterPct     : REAL;           // 0..100 %
    Horn          : BOOL;
    State         : INT;            // 0 IDLE, 10 FILL, 20 HEAT, 30 HOLD, 40 DRAIN, 90 FAULT, 99 ESTOP
    AlarmWord     : DWORD;          // bit n-1 = alarm n (latched)
    FirstOut      : INT;            // first alarm of the current fault (0 = none)
    BatchCount    : DINT;
    Integ         : REAL;           // PI integrator, read-only diagnostic (used by OQ-16)
END_VAR
VAR
    stateTime     : REAL;
    startPrev     : BOOL;
    ackPrev       : BOOL;
    startEdge     : BOOL;
    ackEdge       : BOOL;
    activeCnt     : INT;
    active        : ARRAY[1..7] OF BOOL;
    sensorBad     : BOOL;
    err           : REAL;
    u             : REAL;
    uSat          : REAL;
    i             : INT;
END_VAR
VAR CONSTANT
    S_IDLE        : INT := 0;
    S_FILL        : INT := 10;
    S_HEAT        : INT := 20;
    S_HOLD        : INT := 30;
    S_DRAIN       : INT := 40;
    S_FAULT       : INT := 90;
    S_ESTOP       : INT := 99;
    LVL_LO_VALID  : REAL := -2.0;
    LVL_HI_VALID  : REAL := 102.0;
    TEMP_LO_VALID : REAL := -5.0;
    TEMP_HI_VALID : REAL := 110.0;
END_VAR

// ---- edges and state timer ------------------------------------------
startEdge := StartPb AND NOT startPrev;
ackEdge   := AckPb   AND NOT ackPrev;
startPrev := StartPb;
ackPrev   := AckPb;
stateTime := stateTime + CycleTime;

// ---- emergency stop: highest priority --------------------------------
IF NOT EStopOk THEN
    IF State <> S_ESTOP THEN
        State := S_ESTOP;
        stateTime := 0.0;
    END_IF
    VIn := FALSE; VOut := FALSE; Agitator := FALSE; HeaterPct := 0.0; Horn := FALSE;
    RETURN;
END_IF
IF State = S_ESTOP THEN
    IF ackEdge THEN
        // Alarms latched before the E-stop must still go through the normal
        // alarm reset (refused while the cause is present), so return to FAULT.
        IF AlarmWord <> 16#0 THEN
            State := S_FAULT;
        ELSE
            State := S_IDLE;
        END_IF
        stateTime := 0.0;
    END_IF
    VIn := FALSE; VOut := FALSE; Agitator := FALSE; HeaterPct := 0.0;
    RETURN;
END_IF

// ---- alarm detection -------------------------------------------------
FOR i := 1 TO 7 DO
    active[i] := FALSE;
END_FOR

sensorBad := (Level < LVL_LO_VALID) OR (Level > LVL_HI_VALID)
             OR (Temp < TEMP_LO_VALID) OR (Temp > TEMP_HI_VALID);
IF sensorBad THEN
    active[1] := TRUE;                      // A01 sensor fault (untrusted readings: no other alarms)
ELSE
    active[2] := Level >= LvlHH;            // A02 high-high level
    active[3] := Temp  >= TempHi;           // A03 over-temperature
    active[4] := (State = S_FILL)  AND (stateTime >= TFillMax);     // A04 fill timeout
    active[5] := (State = S_HEAT)  AND (stateTime >= THeatMax);     // A05 heat-up timeout
    active[6] := (State = S_DRAIN) AND (stateTime >= TDrainMax);    // A06 drain timeout
    active[7] := ((State = S_HEAT) OR (State = S_HOLD)) AND (Level < LvlMinHeat); // A07 low level
END_IF

activeCnt := 0;
FOR i := 1 TO 7 DO
    IF active[i] THEN
        activeCnt := activeCnt + 1;
    END_IF
END_FOR

IF activeCnt > 0 THEN
    IF State <> S_FAULT THEN
        IF AlarmWord = 16#0 THEN
            FOR i := 1 TO 7 DO              // first-out = lowest alarm number active this scan
                IF active[i] AND FirstOut = 0 THEN
                    FirstOut := i;
                END_IF
            END_FOR
        END_IF
        State := S_FAULT;
        stateTime := 0.0;
    END_IF
    FOR i := 1 TO 7 DO
        IF active[i] THEN
            AlarmWord := AlarmWord OR SHL(DWORD#1, INT_TO_BYTE(i - 1));
        END_IF
    END_FOR
END_IF

// ---- fault state -----------------------------------------------------
IF State = S_FAULT THEN
    VIn := FALSE; VOut := FALSE; Agitator := FALSE; HeaterPct := 0.0;
    Horn := TRUE;
    IF ackEdge AND (activeCnt = 0) THEN     // reset only when the cause has cleared
        AlarmWord := 16#0;
        FirstOut := 0;
        Horn := FALSE;
        State := S_IDLE;
        stateTime := 0.0;
    END_IF
    RETURN;
END_IF

// ---- operator stop: controlled stop to IDLE --------------------------
IF StopPb AND ((State = S_FILL) OR (State = S_HEAT) OR (State = S_HOLD) OR (State = S_DRAIN)) THEN
    State := S_IDLE;
    stateTime := 0.0;
END_IF

// ---- sequence --------------------------------------------------------
VIn := FALSE; VOut := FALSE; HeaterPct := 0.0;

IF State = S_IDLE THEN
    IF startEdge THEN
        State := S_FILL;
        stateTime := 0.0;
    END_IF
END_IF

IF State = S_FILL THEN
    VIn := TRUE;
    IF Level >= LvlFillTarget THEN
        VIn := FALSE;
        State := S_HEAT;
        stateTime := 0.0;
        Integ := 0.0;
    END_IF
END_IF

IF State = S_HEAT THEN
    IF Temp >= TempSp - TempBand THEN
        State := S_HOLD;
        stateTime := 0.0;
    END_IF
END_IF

IF (State = S_HEAT) OR (State = S_HOLD) THEN
    err := TempSp - Temp;
    u := Kp * err + Integ;
    uSat := LIMIT(0.0, u, 100.0);
    IF u = uSat THEN                         // conditional anti-windup
        Integ := Integ + Ki * err * CycleTime;
    END_IF
    HeaterPct := uSat;
    IF (State = S_HOLD) AND (stateTime >= HoldTime) THEN
        State := S_DRAIN;
        stateTime := 0.0;
        HeaterPct := 0.0;
    END_IF
END_IF

IF State = S_DRAIN THEN
    VOut := TRUE;
    HeaterPct := 0.0;
    IF Level <= LvlDrainLow THEN
        VOut := FALSE;
        BatchCount := BatchCount + 1;
        State := S_IDLE;
        stateTime := 0.0;
    END_IF
END_IF

// ---- equipment interlocks (applied last: no state can bypass them) ---
Agitator := ((State = S_FILL) OR (State = S_HEAT) OR (State = S_HOLD) OR (State = S_DRAIN))
            AND (Level >= LvlMinAgit);
IF (Level < LvlMinHeat) OR (NOT Agitator) THEN
    HeaterPct := 0.0;
END_IF
Horn := FALSE;
END_FUNCTION_BLOCK
