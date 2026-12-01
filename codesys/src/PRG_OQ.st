// =============================================================================
// PRG_OQ - the 17 OQ scenarios of sim/oq_scenarios.py, run on the CODESYS runtime.
// Each scenario has its own controller instance c[k], plant p[k] and rig rig[k], all
// starting from their declared initial values. A scenario executes its scans in a
// loop with dt = 0.1 s per scan, faster than real time: the controller only sees
// CycleTime, so the result is the same as 100 ms real-time scans.
// One scenario runs per task cycle; results go to GVL_OQ.
//
// Val[k, ..] holds the measured values (see codesys/build_and_test.py for labels).
// =============================================================================
PROGRAM PRG_OQ
VAR
    c        : ARRAY[1..17] OF FB_BatchReactor;
    p        : ARRAY[1..17] OF ST_Plant;
    rig      : ARRAY[1..17] OF ST_Rig;
    k        : INT := 0;         // scenario to run this cycle
    j        : DINT;             // scan loop counter
    ok       : BOOL;
    b1       : BOOL;
    b2       : BOOL;
    b3       : BOOL;
    b4       : BOOL;
    t0       : REAL;
    n1       : INT;
END_VAR
VAR CONSTANT
    IDLE : INT := 0;  FILL : INT := 10;  HEAT : INT := 20;  HOLD : INT := 30;
    DRAIN : INT := 40;  FAULT : INT := 90;  ESTOP : INT := 99;
END_VAR

IF GVL_OQ.AllDone THEN
    RETURN;
END_IF
k := k + 1;

CASE k OF
1:  // OQ-01 complete automatic batch cycle
    rig[1].Start := TRUE;  FC_RigScan(c[1], p[1], rig[1]);  rig[1].Start := FALSE;  FC_RigScan(c[1], p[1], rig[1]);
    ok := FALSE;
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[1], p[1], rig[1]);
        IF (c[1].State = IDLE) AND (c[1].BatchCount = 1) THEN ok := TRUE; EXIT; END_IF
    END_FOR
    GVL_OQ.Pass[1] := ok AND (c[1].BatchCount = 1) AND (c[1].AlarmWord = 0)
        AND (rig[1].SeqLen = 5) AND (rig[1].Seq[1] = FILL) AND (rig[1].Seq[2] = HEAT) AND (rig[1].Seq[3] = HOLD)
        AND (rig[1].Seq[4] = DRAIN) AND (rig[1].Seq[5] = IDLE)
        AND (p[1].Level <= 5.5) AND (rig[1].PeakTemp >= 58.0) AND (rig[1].PeakTemp <= 64.0);
    GVL_OQ.Val[1, 1] := BOOL_TO_REAL(ok);
    GVL_OQ.Val[1, 2] := DINT_TO_REAL(c[1].BatchCount);
    GVL_OQ.Val[1, 3] := DWORD_TO_REAL(c[1].AlarmWord);
    GVL_OQ.Val[1, 4] := p[1].Level;
    GVL_OQ.Val[1, 5] := rig[1].PeakTemp;
    GVL_OQ.Val[1, 6] := DINT_TO_REAL(rig[1].N) * 0.1;

2:  // OQ-02 hold time
    rig[2].Start := TRUE;  FC_RigScan(c[2], p[2], rig[2]);  rig[2].Start := FALSE;  FC_RigScan(c[2], p[2], rig[2]);
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[2], p[2], rig[2]);
        IF c[2].State = HOLD THEN EXIT; END_IF
    END_FOR
    t0 := DINT_TO_REAL(rig[2].N) * 0.1;
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[2], p[2], rig[2]);
        IF c[2].State = DRAIN THEN EXIT; END_IF
    END_FOR
    GVL_OQ.Val[2, 1] := DINT_TO_REAL(rig[2].N) * 0.1 - t0;
    GVL_OQ.Pass[2] := (GVL_OQ.Val[2, 1] >= 29.5) AND (GVL_OQ.Val[2, 1] <= 30.5);

3:  // OQ-03 Start is edge-triggered: hold Start through the whole batch
    rig[3].Start := TRUE;
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[3], p[3], rig[3]);
        IF c[3].BatchCount = 1 THEN EXIT; END_IF
    END_FOR
    FOR j := 1 TO 300 DO FC_RigScan(c[3], p[3], rig[3]); END_FOR
    GVL_OQ.Pass[3] := (c[3].BatchCount = 1) AND (c[3].State = IDLE);
    GVL_OQ.Val[3, 1] := DINT_TO_REAL(c[3].BatchCount);
    GVL_OQ.Val[3, 2] := INT_TO_REAL(c[3].State);

4:  // OQ-04 interlocks over a full batch
    rig[4].Start := TRUE;  FC_RigScan(c[4], p[4], rig[4]);  rig[4].Start := FALSE;  FC_RigScan(c[4], p[4], rig[4]);
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[4], p[4], rig[4]);
        IF c[4].BatchCount = 1 THEN EXIT; END_IF
    END_FOR
    GVL_OQ.Pass[4] := (rig[4].HeaterViol = 0) AND (rig[4].AgitViol = 0);
    GVL_OQ.Val[4, 1] := DINT_TO_REAL(rig[4].HeaterViol);
    GVL_OQ.Val[4, 2] := DINT_TO_REAL(rig[4].AgitViol);

5:  // OQ-05 operator Stop during heating
    rig[5].Start := TRUE;  FC_RigScan(c[5], p[5], rig[5]);  rig[5].Start := FALSE;  FC_RigScan(c[5], p[5], rig[5]);
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[5], p[5], rig[5]);
        IF c[5].State = HEAT THEN EXIT; END_IF
    END_FOR
    FOR j := 1 TO 100 DO FC_RigScan(c[5], p[5], rig[5]); END_FOR
    rig[5].Stop := TRUE;  FC_RigScan(c[5], p[5], rig[5]);  rig[5].Stop := FALSE;  FC_RigScan(c[5], p[5], rig[5]);
    GVL_OQ.Pass[5] := (c[5].State = IDLE) AND NOT c[5].VIn AND NOT c[5].VOut AND NOT c[5].Agitator
                      AND (c[5].HeaterPct = 0.0);
    GVL_OQ.Val[5, 1] := INT_TO_REAL(c[5].State);
    GVL_OQ.Val[5, 2] := c[5].HeaterPct;
    GVL_OQ.Val[5, 3] := BOOL_TO_REAL(c[5].Agitator);

6:  // OQ-06 emergency stop, restart needs release AND reset
    rig[6].Start := TRUE;  FC_RigScan(c[6], p[6], rig[6]);  rig[6].Start := FALSE;  FC_RigScan(c[6], p[6], rig[6]);
    FOR j := 1 TO 300 DO FC_RigScan(c[6], p[6], rig[6]); END_FOR
    rig[6].EStopOk := FALSE;
    FOR j := 1 TO 10 DO FC_RigScan(c[6], p[6], rig[6]); END_FOR
    b1 := (c[6].State = ESTOP) AND NOT (c[6].VIn OR c[6].VOut OR c[6].Agitator) AND (c[6].HeaterPct = 0.0);
    rig[6].Start := TRUE;
    FOR j := 1 TO 50 DO FC_RigScan(c[6], p[6], rig[6]); END_FOR
    rig[6].Start := FALSE;
    b2 := c[6].State = ESTOP;
    rig[6].EStopOk := TRUE;
    FOR j := 1 TO 20 DO FC_RigScan(c[6], p[6], rig[6]); END_FOR
    b3 := c[6].State = ESTOP;
    rig[6].Ack := TRUE;  FC_RigScan(c[6], p[6], rig[6]);  rig[6].Ack := FALSE;  FC_RigScan(c[6], p[6], rig[6]);
    GVL_OQ.Pass[6] := b1 AND b2 AND b3 AND (c[6].State = IDLE);
    GVL_OQ.Val[6, 1] := BOOL_TO_REAL(b1);
    GVL_OQ.Val[6, 2] := BOOL_TO_REAL(b2);
    GVL_OQ.Val[6, 3] := BOOL_TO_REAL(b3);
    GVL_OQ.Val[6, 4] := INT_TO_REAL(c[6].State);

7, 8, 9, 10, 11:  // OQ-07..11 fault scenarios: inject the fault, run until FAULT
    CASE k OF
        7:  p[k].QIn := 0.2;              n1 := 4;   // fill timeout -> A04
        8:  p[k].HeaterKw := 5.0;         n1 := 5;   // heat-up timeout -> A05
        9:  p[k].HeaterStuckOn := TRUE;   n1 := 3;   // over-temperature -> A03
        10: p[k].VInStuckOpen := TRUE;    n1 := 2;   // high-high level -> A02
        11: p[k].QOut := 0.0;             n1 := 6;   // drain timeout -> A06
    END_CASE
    rig[k].Start := TRUE;  FC_RigScan(c[k], p[k], rig[k]);  rig[k].Start := FALSE;  FC_RigScan(c[k], p[k], rig[k]);
    FOR j := 1 TO 9000 DO
        FC_RigScan(c[k], p[k], rig[k]);
        IF c[k].State = FAULT THEN EXIT; END_IF
    END_FOR
    b1 := NOT c[k].VIn AND NOT c[k].VOut AND NOT c[k].Agitator AND (c[k].HeaterPct = 0.0) AND c[k].Horn;
    GVL_OQ.Pass[k] := (c[k].State = FAULT) AND (c[k].FirstOut = n1) AND b1;
    GVL_OQ.Val[k, 1] := INT_TO_REAL(c[k].State);
    GVL_OQ.Val[k, 2] := INT_TO_REAL(c[k].FirstOut);
    GVL_OQ.Val[k, 3] := BOOL_TO_REAL(b1);
    GVL_OQ.Val[k, 4] := DINT_TO_REAL(rig[k].N) * 0.1;
    GVL_OQ.Val[k, 5] := p[k].Temp;
    GVL_OQ.Val[k, 6] := p[k].Level;

12: // OQ-12 leak develops while heating -> low level A07
    rig[12].Start := TRUE;  FC_RigScan(c[12], p[12], rig[12]);  rig[12].Start := FALSE;  FC_RigScan(c[12], p[12], rig[12]);
    FOR j := 1 TO 6000 DO
        FC_RigScan(c[12], p[12], rig[12]);
        IF c[12].State = HEAT THEN EXIT; END_IF
    END_FOR
    p[12].Leak := 0.8;
    FOR j := 1 TO 3000 DO
        FC_RigScan(c[12], p[12], rig[12]);
        IF c[12].State = FAULT THEN EXIT; END_IF
    END_FOR
    b1 := NOT c[12].VIn AND NOT c[12].VOut AND NOT c[12].Agitator AND (c[12].HeaterPct = 0.0) AND c[12].Horn;
    GVL_OQ.Pass[12] := (c[12].State = FAULT) AND (c[12].FirstOut = 7) AND b1;
    GVL_OQ.Val[12, 1] := INT_TO_REAL(c[12].State);
    GVL_OQ.Val[12, 2] := INT_TO_REAL(c[12].FirstOut);
    GVL_OQ.Val[12, 3] := p[12].Level;
    GVL_OQ.Val[12, 4] := BOOL_TO_REAL(b1);

13: // OQ-13 implausible temperature reading -> sensor fault A01
    rig[13].Start := TRUE;  FC_RigScan(c[13], p[13], rig[13]);  rig[13].Start := FALSE;  FC_RigScan(c[13], p[13], rig[13]);
    FOR j := 1 TO 200 DO FC_RigScan(c[13], p[13], rig[13]); END_FOR
    p[13].TempOverride := -50.0;
    p[13].TempOverrideEn := TRUE;
    FOR j := 1 TO 10 DO FC_RigScan(c[13], p[13], rig[13]); END_FOR
    GVL_OQ.Pass[13] := (c[13].State = FAULT) AND (c[13].FirstOut = 1) AND NOT c[13].VIn AND (c[13].HeaterPct = 0.0);
    GVL_OQ.Val[13, 1] := INT_TO_REAL(c[13].State);
    GVL_OQ.Val[13, 2] := INT_TO_REAL(c[13].FirstOut);

14: // OQ-14 reset refused while the cause is present, accepted once cleared
    p[14].HeaterStuckOn := TRUE;
    rig[14].Start := TRUE;  FC_RigScan(c[14], p[14], rig[14]);  rig[14].Start := FALSE;  FC_RigScan(c[14], p[14], rig[14]);
    FOR j := 1 TO 9000 DO
        FC_RigScan(c[14], p[14], rig[14]);
        IF c[14].State = FAULT THEN EXIT; END_IF
    END_FOR
    p[14].HeaterStuckOn := FALSE;
    p[14].Temp := 90.0;                                  // still above the alarm limit
    rig[14].Ack := TRUE;  FC_RigScan(c[14], p[14], rig[14]);  b1 := c[14].State = FAULT;   // check every scan of the pulse
    rig[14].Ack := FALSE; FC_RigScan(c[14], p[14], rig[14]);  b1 := b1 AND (c[14].State = FAULT);
    FOR j := 1 TO 3000 DO
        FC_RigScan(c[14], p[14], rig[14]);
        IF p[14].Temp < 70.0 THEN EXIT; END_IF
    END_FOR
    rig[14].Ack := TRUE;  FC_RigScan(c[14], p[14], rig[14]);  rig[14].Ack := FALSE;  FC_RigScan(c[14], p[14], rig[14]);
    GVL_OQ.Pass[14] := b1 AND (c[14].State = IDLE) AND (c[14].AlarmWord = 0) AND (c[14].FirstOut = 0);
    GVL_OQ.Val[14, 1] := BOOL_TO_REAL(b1);
    GVL_OQ.Val[14, 2] := INT_TO_REAL(c[14].State);
    GVL_OQ.Val[14, 3] := DWORD_TO_REAL(c[14].AlarmWord);

15: // OQ-15 first-out keeps the original cause (controller stepped directly)
    c[15](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE, AckPb := FALSE, Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    n1 := c[15].FirstOut;
    c[15](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE, AckPb := FALSE, Level := 96.0, Temp := 80.0, CycleTime := 0.1);
    GVL_OQ.Pass[15] := (n1 = 2) AND (c[15].FirstOut = 2) AND (c[15].AlarmWord = 16#6);
    GVL_OQ.Val[15, 1] := INT_TO_REAL(c[15].FirstOut);
    GVL_OQ.Val[15, 2] := DWORD_TO_REAL(c[15].AlarmWord);

16: // OQ-16 no PI windup with the heater saturated
    p[16].HeaterKw := 5.0;
    c[16].THeatMax := 1.0E6;
    rig[16].Start := TRUE;  FC_RigScan(c[16], p[16], rig[16]);  rig[16].Start := FALSE;  FC_RigScan(c[16], p[16], rig[16]);
    FOR j := 1 TO 5000 DO FC_RigScan(c[16], p[16], rig[16]); END_FOR
    GVL_OQ.Pass[16] := c[16].Integ < 500.0;
    GVL_OQ.Val[16, 1] := c[16].Integ;

17: // OQ-17 E-stop during a fault keeps latched alarms and first-out
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := FALSE, Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := FALSE, AckPb := FALSE, Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := FALSE, Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := TRUE,  Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    b1 := (c[17].State = FAULT) AND (c[17].FirstOut = 2);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := FALSE, Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := TRUE,  Level := 96.0, Temp := 20.0, CycleTime := 0.1);
    b2 := c[17].State = FAULT;
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := FALSE, Level := 50.0, Temp := 20.0, CycleTime := 0.1);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := TRUE,  Level := 50.0, Temp := 20.0, CycleTime := 0.1);
    b3 := (c[17].State = IDLE) AND (c[17].AlarmWord = 0) AND (c[17].FirstOut = 0);
    c[17](StartPb := FALSE, StopPb := FALSE, EStopOk := TRUE,  AckPb := FALSE, Level := 50.0, Temp := 80.0, CycleTime := 0.1);
    b4 := c[17].FirstOut = 3;
    GVL_OQ.Pass[17] := b1 AND b2 AND b3 AND b4;
    GVL_OQ.Val[17, 1] := BOOL_TO_REAL(b1);
    GVL_OQ.Val[17, 2] := BOOL_TO_REAL(b2);
    GVL_OQ.Val[17, 3] := BOOL_TO_REAL(b3);
    GVL_OQ.Val[17, 4] := INT_TO_REAL(c[17].FirstOut);
END_CASE

IF (k >= 1) AND (k <= 17) THEN
    GVL_OQ.Done[k] := TRUE;
    IF GVL_OQ.Pass[k] THEN
        GVL_OQ.NPassed := GVL_OQ.NPassed + 1;
    END_IF
END_IF
IF k >= 17 THEN
    GVL_OQ.AllDone := TRUE;
END_IF
END_PROGRAM
