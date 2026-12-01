// =============================================================================
// PLC_PRG - real-time simulation for the HMI. Runs in MainTask every 100 ms:
// sensor readings, one controller scan, one plant step (same order as the tests).
// =============================================================================
PROGRAM PLC_PRG
VAR
    fbReactor : FB_BatchReactor;
    i         : INT;
END_VAR

IF GVL_Sim.Plant.LevelOverrideEn THEN
    GVL_Sim.LevelIn := GVL_Sim.Plant.LevelOverride;
ELSE
    GVL_Sim.LevelIn := GVL_Sim.Plant.Level;
END_IF
IF GVL_Sim.Plant.TempOverrideEn THEN
    GVL_Sim.TempIn := GVL_Sim.Plant.TempOverride;
ELSE
    GVL_Sim.TempIn := GVL_Sim.Plant.Temp;
END_IF

fbReactor(StartPb := GVL_Sim.StartPb, StopPb := GVL_Sim.StopPb, EStopOk := GVL_Sim.EStopOk,
          AckPb := GVL_Sim.AckPb, Level := GVL_Sim.LevelIn, Temp := GVL_Sim.TempIn, CycleTime := 0.1);
FC_PlantModel(VIn := fbReactor.VIn, VOut := fbReactor.VOut, HeaterPct := fbReactor.HeaterPct,
              CycleTime := 0.1, Plant := GVL_Sim.Plant);

// ---- values for the HMI ----------------------------------------------
GVL_Sim.HeaterOn := fbReactor.HeaterPct > 0.0;
FOR i := 1 TO 7 DO
    GVL_Sim.Alarm[i] := (fbReactor.AlarmWord AND SHL(DWORD#1, INT_TO_BYTE(i - 1))) <> 0;
END_FOR

CASE fbReactor.State OF
    0:  GVL_Sim.StateText := 'IDLE';
    10: GVL_Sim.StateText := 'FILL';
    20: GVL_Sim.StateText := 'HEAT';
    30: GVL_Sim.StateText := 'HOLD';
    40: GVL_Sim.StateText := 'DRAIN';
    90: GVL_Sim.StateText := 'FAULT';
    99: GVL_Sim.StateText := 'E-STOP';
ELSE
    GVL_Sim.StateText := '?';
END_CASE
END_PROGRAM
