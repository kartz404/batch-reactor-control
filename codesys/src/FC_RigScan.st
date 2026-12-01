// =============================================================================
// FC_RigScan - one scan of an OQ test rig, exactly like Rig.scan() in
// sim/oq_scenarios.py: take the sensor readings, run the controller with them,
// step the plant with the controller outputs, then update the log.
// =============================================================================
FUNCTION FC_RigScan : BOOL
VAR_IN_OUT
    Ctrl     : FB_BatchReactor;
    Pl       : ST_Plant;
    Rig      : ST_Rig;
END_VAR
VAR
    lvlIn    : REAL;
    tempIn   : REAL;
END_VAR

// ---- sensor readings (override = simulated broken transmitter) -------
IF Pl.LevelOverrideEn THEN lvlIn := Pl.LevelOverride; ELSE lvlIn := Pl.Level; END_IF
IF Pl.TempOverrideEn THEN tempIn := Pl.TempOverride; ELSE tempIn := Pl.Temp; END_IF

// ---- controller scan, then plant step ------------------------------
Ctrl(StartPb := Rig.Start, StopPb := Rig.Stop, EStopOk := Rig.EStopOk, AckPb := Rig.Ack,
     Level := lvlIn, Temp := tempIn, CycleTime := 0.1);
FC_PlantModel(VIn := Ctrl.VIn, VOut := Ctrl.VOut, HeaterPct := Ctrl.HeaterPct,
              CycleTime := 0.1, Plant := Pl);

// ---- log -------------------------------------------------------------
Rig.N := Rig.N + 1;
IF Pl.Temp > Rig.PeakTemp THEN Rig.PeakTemp := Pl.Temp; END_IF
IF (lvlIn < 20.0) AND (Ctrl.HeaterPct > 0.0) THEN Rig.HeaterViol := Rig.HeaterViol + 1; END_IF
IF (lvlIn < 15.0) AND Ctrl.Agitator THEN Rig.AgitViol := Rig.AgitViol + 1; END_IF
IF (Ctrl.State <> Rig.LastState) AND (Rig.SeqLen < 10) THEN
    Rig.SeqLen := Rig.SeqLen + 1;
    Rig.Seq[Rig.SeqLen] := Ctrl.State;
END_IF
Rig.LastState := Ctrl.State;
FC_RigScan := TRUE;
END_FUNCTION
