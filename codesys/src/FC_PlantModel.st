// =============================================================================
// FC_PlantModel - first-order vessel model (logic testing only).
// Same equations, in the same order, as Plant.step() in sim/plant.py.
// It is NOT a validated process model.
// =============================================================================
FUNCTION FC_PlantModel : BOOL
VAR_INPUT
    VIn       : BOOL;    // inlet valve command from the controller
    VOut      : BOOL;    // outlet valve command
    HeaterPct : REAL;    // heater command 0..100 %
    CycleTime : REAL;    // s
END_VAR
VAR_IN_OUT
    Plant     : ST_Plant;   // state lives with the caller, so it survives between calls
END_VAR
VAR
    vInEff    : BOOL;
    heatEff   : REAL;
    flow      : REAL;
    cap       : REAL;
    dTemp     : REAL;
END_VAR

// ---- fault injection: a stuck actuator ignores the controller -------
vInEff := VIn OR Plant.VInStuckOpen;
IF Plant.HeaterStuckOn THEN
    heatEff := 100.0;
ELSE
    heatEff := HeaterPct;
END_IF

// ---- level: integrate net flow, clamp to 0..100 % -------------------
flow := -Plant.Leak;
IF vInEff THEN
    flow := flow + Plant.QIn;
END_IF
IF VOut THEN
    flow := flow - Plant.QOut;
END_IF
Plant.Level := LIMIT(0.0, Plant.Level + flow * CycleTime, 100.0);

// ---- temperature: heat in minus loss to ambient, divided by a -------
// ---- thermal capacity that grows with the (new) contents -----------
cap := 20.0 + 1.0 * Plant.Level;
dTemp := (Plant.HeaterKw * heatEff / 100.0 - Plant.Loss * (Plant.Temp - Plant.TAmb)) / cap;
Plant.Temp := Plant.Temp + dTemp * CycleTime;
FC_PlantModel := TRUE;
END_FUNCTION
