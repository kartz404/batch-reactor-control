# Interview notes

Short answers to the questions this project is likely to raise. Each one points to the code that backs it up.

## Why are the interlocks applied last?
The end of `FB_BatchReactor` recalculates the agitator and forces the heater to 0 whenever level < 20 % or the agitator is off.
Because this runs after every state's logic, it does not matter what a state wrote to `HeaterPct`. If someone later edits
HEAT or DRAIN and makes a mistake, the heater still cannot run dry. The safety rule lives in one place instead of being
repeated in every state. Checked by OQ-04 (zero violating scans over a full batch).

## How does the conditional anti-windup work?
The PI output is `u = Kp*err + integ`, clamped to 0..100 %. The integrator is only updated when `u` was not clamped (`u = uSat`).
While the heater is saturated at 100 % the integral stops growing, so when the temperature reaches setpoint the controller
does not have a large stored integral to unwind, which is what causes overshoot. OQ-16 holds the heater saturated for 500 s
and checks that the integrator stays bounded.

## Why are Start and Ack edge-detected?
A push button stays pressed for many scans (a 0.3 s press is 3 scans at 100 ms). Acting on the level would let a held or
stuck button start batch after batch, or acknowledge an alarm the moment it appears. The rising edge (`StartPb AND NOT startPrev`)
gives exactly one action per press. OQ-03 holds Start down through a whole batch and checks that no second batch starts.

## What is first-out for?
One fault often causes others: a stuck inlet valve gives high-high level, and maybe then something else. The operator needs
the root cause, not the last alarm. `FirstOut` records the first alarm of a fault (lowest number if several arrive in the same
scan) and is not overwritten by later ones. OQ-15 checks this, and OQ-17 checks that an E-stop in between does not lose it.

## Why is the reset refused while the cause is present?
If Ack cleared an alarm whose cause was still there, the sequence could restart into the same dangerous condition, and the
operator would learn to press Ack without looking. The FB only resets when `activeCnt = 0` in the same scan. OQ-14 tries
an Ack at 90 degC (refused) and again below the limit (accepted).

## What does the OQ protocol prove, and what does it not?
It proves that the logic does what the FS says, under the listed normal and fault cases, against a simple plant model,
and it traces every test back to a URS requirement. It does not prove that the model matches a real vessel, that the
I/O wiring or scaling is right, that the E-stop circuit is safe (a real E-stop is hard-wired and safety-rated, the PLC only
sees its status), or anything about cases that were not tested. The PLC evidence is the CODESYS runtime in simulation mode
(`CODESYS_OQ_results.md`): a real IEC 61131-3 compiler and runtime, but on a PC with a simulated plant, so scan-time jitter and
real I/O are not covered. The Siemens SCL version has only been run in a software interpreter (`SCL_cross_check.md`), not on a Siemens CPU.

Planting bugs showed a concrete limit: if the heater interlock threshold is weakened from 20 % to 10 %, no test fails, because
the sequence never asks for heat below 20 % (alarm A07 trips first). The interlock is a backstop for future mistakes, and
black-box tests cannot reach a backstop; that is why it is also checked by code review. The same exercise found that OQ-14
only checked the state after the Ack pulse, so a reset that ignored the cause and re-faulted one scan later would pass.
OQ-14 now checks every scan.

## The first PI tuning
The first gains gave 6.8 degC of overshoot over the 60 degC setpoint, which the tests exposed. The PI was retuned to the
current Kp = 6.0, Ki = 0.05; the reference model's nominal batch now peaks at 59.9 degC (`docs/OQ_results.md`, OQ-01).
<!-- TODO: add the original gains. -->

## A bug the tests found late
An E-stop pressed during a FAULT, followed by the reset, used to go straight to IDLE and leave the old alarm word latched.
The next, unrelated fault then showed the wrong first-out. The fix: the reset from ESTOP goes back to FAULT while alarms are
latched, so they go through the normal reset rules. OQ-17 covers it, in both the Python model and the SCL.

## Why CODESYS, and what changed in the port from SCL
TIA Portal needs a licence; CODESYS is free and is a full IEC 61131-3 environment, so the PLC implementation was done there.
SCL and ST are close, and the port changed only syntax: no `#` before local names, `SHL(DWORD#1, INT_TO_BYTE(i - 1))`
instead of `SHL(IN := DW#16#1, N := ...)`, and `LIMIT(0.0, u, 100.0)`. One output was added, `Integ`, so OQ-16 can read
the integrator from outside the block. In the test program a variable called `r` had to be renamed because `R` and `S` are
reserved in CODESYS ST (reset/set operators). Otherwise the sequence, alarm and PI logic is the same statement for statement. That is checked rather than assumed: the same 17 scenarios
give the same values on the runtime as in Python (OQ-01 peak 59.92 degC, 220.3 s).

## How the OQ runs on the PLC
`PRG_OQ` holds 17 separate controller, plant and test-rig instances and steps each scenario scan by scan with a 0.1 s cycle time.
The scenarios are deterministic, so they can run faster than real time. `codesys/build_and_test.py` runs inside CODESYS's script
engine: it creates the project, imports the sources, builds, logs in to the simulation runtime, starts it, and reads the pass flags
and values back. The HMI program `PLC_PRG` is separate and runs in a 100 ms task, so the operator screen behaves in real time.
