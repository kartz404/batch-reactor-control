// Results of the OQ run (PRG_OQ). Read back by codesys/build_and_test.py.
VAR_GLOBAL
    Done     : ARRAY[1..17] OF BOOL;
    Pass     : ARRAY[1..17] OF BOOL;
    Val      : ARRAY[1..17, 1..6] OF REAL;   // measured values, meaning per test in PRG_OQ
    NPassed  : INT;
    AllDone  : BOOL;
END_VAR
