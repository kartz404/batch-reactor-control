// Simulated vessel state, parameters and fault switches. Field-for-field copy of the
// Plant dataclass in sim/plant.py (the Python "None" overrides become enable + value).
TYPE ST_Plant :
STRUCT
    Level           : REAL := 0.0;     // % vessel contents
    Temp            : REAL := 20.0;    // degC
    TAmb            : REAL := 20.0;    // degC ambient
    QIn             : REAL := 1.0;     // %/s with inlet valve open
    QOut            : REAL := 1.5;     // %/s with outlet valve open
    Leak            : REAL := 0.0;     // %/s unplanned loss
    HeaterKw        : REAL := 100.0;   // heat input at 100 % output
    Loss            : REAL := 0.3;     // heat loss coefficient to ambient
    // ---- fault injection ----
    VInStuckOpen    : BOOL := FALSE;
    HeaterStuckOn   : BOOL := FALSE;
    LevelOverrideEn : BOOL := FALSE;
    LevelOverride   : REAL := 0.0;
    TempOverrideEn  : BOOL := FALSE;
    TempOverride    : REAL := 0.0;
END_STRUCT
END_TYPE
