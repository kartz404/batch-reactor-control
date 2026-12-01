# Functional Specification (FS)

Traceability: each function lists the URS items it satisfies and the OQ tests that verify it.

## 1. Process and I/O list

| Tag | Description | Type | Range / state |
|-----|-------------|------|---------------|
| LT-101 | Vessel level transmitter | AI (4-20 mA, scaled) | 0-100 % |
| TT-101 | Vessel temperature transmitter | AI (scaled) | 0-100 degC (plausible -5..110) |
| XV-101 | Inlet valve | DO | 1 = open |
| XV-102 | Outlet valve | DO | 1 = open |
| M-101 | Agitator motor contactor | DO | 1 = run |
| H-101 | Heater power (SSR / SCR) | AO | 0-100 % |
| HN-101 | Alarm horn | DO | 1 = sound |
| PB-START | Start push button | DI | NO, momentary |
| PB-STOP | Stop push button | DI | NO, momentary |
| ES-101 | Emergency stop | DI | NC contact, 1 = healthy |
| PB-ACK | Acknowledge / reset | DI | NO, momentary |

## 2. State machine

| State | Value | Entry condition | Outputs | Exit condition |
|-------|-------|-----------------|---------|----------------|
| IDLE | 0 | power-up, batch done, stop, alarm reset | all off | Start edge -> FILL |
| FILL | 10 | Start | XV-101 open | level >= 80 % -> HEAT |
| HEAT | 20 | fill complete | heater PI, agitator | temp >= 58 degC -> HOLD |
| HOLD | 30 | at temperature | heater PI, agitator | 30 s elapsed -> DRAIN |
| DRAIN | 40 | hold complete | XV-102 open, agitator while level >= 15 % | level <= 5 % -> IDLE (batch +1) |
| FAULT | 90 | any alarm | all off, horn on | Ack edge and cause cleared -> IDLE |
| ESTOP | 99 | E-stop contact open | all off | contact healthy and Ack edge -> FAULT if alarms are latched, else IDLE |

## 3. Functions

| Ref | Function | URS | OQ |
|-----|----------|-----|----|
| FS-01 | Automatic sequence per the table above | 01, 03 | OQ-01, OQ-02 |
| FS-02 | Start and Ack inputs are edge-detected | 02, 11 | OQ-03, OQ-14 |
| FS-03 | Heater interlock (level >= 20 %, agitator running) and agitator interlock (level >= 15 %) applied after the sequence logic so no state bypasses them | 04, 05 | OQ-04 |
| FS-04 | Operator Stop returns to IDLE with outputs off | 07 | OQ-05 |
| FS-05 | E-stop has priority over everything, needs release plus Ack; alarms latched before the E-stop are kept and must be reset normally | 06, 11 | OQ-06, OQ-17 |
| FS-06 | Alarm detection and latching (table below) | 08, 09 | OQ-07 to OQ-13 |
| FS-07 | First-out recording and reset logic | 10, 11 | OQ-14, OQ-15 |
| FS-08 | PI temperature control with conditional anti-windup (Kp 6, Ki 0.05, output 0-100 %) | 03 | OQ-01, OQ-16 |
| FS-09 | Batch counter increments when a drain completes | 12 | OQ-01 |

## 4. Alarm table

| No. | Alarm | Condition | Priority order |
|-----|-------|-----------|----------------|
| A01 | Sensor fault | level outside -2..102 % or temp outside -5..110 degC (other alarms suppressed while readings are untrusted) | 1 |
| A02 | High-high level | level >= 95 % | 2 |
| A03 | Over-temperature | temp >= 75 degC | 3 |
| A04 | Fill timeout | FILL longer than 120 s | 4 |
| A05 | Heat-up timeout | HEAT longer than 300 s | 5 |
| A06 | Drain timeout | DRAIN longer than 120 s | 6 |
| A07 | Low level while heating | level < 20 % in HEAT or HOLD | 7 |

If several alarms appear in the same scan, first-out is the lowest number.
