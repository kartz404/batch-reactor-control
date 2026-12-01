"""Operational Qualification (OQ) scenarios run against the reference controller + plant model.

Each scenario returns (id, description, expected, actual, passed).
"""
from controller import (Controller, Params, IDLE, FILL, HEAT, HOLD, DRAIN, FAULT, ESTOP,
                        A_SENSOR, A_HH_LEVEL, A_OVERTEMP, A_FILL_TMO, A_HEAT_TMO,
                        A_DRAIN_TMO, A_LOW_LEVEL)
from plant import Plant

DT = 0.1  # s scan time


class Rig:
    def __init__(self, plant=None, params=None):
        self.c = Controller(params or Params())
        self.pl = plant or Plant()
        self.t = 0.0
        self.start = self.stop = self.ack = False
        self.estop_ok = True
        self.log = []  # (t, state, level, temp, heater, agitator)

    def scan(self):
        lvl_in = self.pl.level_reading     # value the controller actually saw this scan
        o = self.c.step(DT, self.start, self.stop, self.estop_ok, self.ack,
                        lvl_in, self.pl.temp_reading)
        self.pl.step(DT, o.v_in, o.v_out, o.heater_pct)
        self.t += DT
        self.log.append((self.t, self.c.state, lvl_in, self.pl.temp, o.heater_pct, o.agitator, o))
        return o

    def run(self, seconds, until=None):
        for _ in range(int(round(seconds / DT))):
            self.scan()
            if until and until(self):
                return True
        return until is None

    def pulse(self, name):
        setattr(self, name, True)
        self.scan()
        setattr(self, name, False)
        self.scan()


def _res(i, d, e, a, ok):
    return (i, d, e, a, bool(ok))


def oq01_full_cycle():
    r = Rig()
    r.pulse("start")
    seq = []
    ok = r.run(600, until=lambda x: (not seq or seq[-1] != x.c.state) and not seq.append(x.c.state) and False
               or (x.c.state == IDLE and x.c.batch_count == 1))
    maxT = max(l[3] for l in r.log)
    passed = (ok and r.c.batch_count == 1 and r.c.alarm_word == 0
              and [s for i, s in enumerate(seq) if i == 0 or s != seq[i - 1]] == [FILL, HEAT, HOLD, DRAIN, IDLE]
              and r.pl.level <= 5.5 and 58.0 <= maxT <= 64.0)
    return _res("OQ-01", "Complete automatic batch cycle (fill, heat, hold, drain)",
                "Sequence FILL>HEAT>HOLD>DRAIN>IDLE, 1 batch, no alarms, level <=5%, peak temp 58-64 degC",
                f"ok={ok}, batches={r.c.batch_count}, alarms={r.c.alarm_word}, level={r.pl.level:.1f}%, peak={maxT:.1f} degC, t={r.t:.0f}s",
                passed)


def oq02_hold_time():
    r = Rig()
    r.pulse("start")
    r.run(600, until=lambda x: x.c.state == HOLD)
    t0 = r.t
    r.run(600, until=lambda x: x.c.state == DRAIN)
    held = r.t - t0
    return _res("OQ-02", "Hold step lasts the configured hold time (30 s)",
                "29.5 s <= hold <= 30.5 s", f"hold = {held:.1f} s", 29.5 <= held <= 30.5)


def oq03_start_edge():
    r = Rig()
    r.start = True            # operator holds button down for the whole batch
    r.run(600, until=lambda x: x.c.batch_count == 1)
    r.run(30)                 # button still held after the batch ends
    return _res("OQ-03", "Start is edge-triggered: holding Start does not begin a second batch",
                "batch count stays 1, state IDLE after 30 s", f"batches={r.c.batch_count}, state={r.c.state}",
                r.c.batch_count == 1 and r.c.state == IDLE)


def oq04_interlocks():
    r = Rig()
    r.pulse("start")
    r.run(600, until=lambda x: x.c.batch_count == 1)
    bad_heat = [l for l in r.log if l[2] < 20.0 and l[4] > 0.0]
    bad_agit = [l for l in r.log if l[2] < 15.0 and l[5]]
    return _res("OQ-04", "Heater only runs with level >=20%, agitator only with level >=15%",
                "0 scans violating either interlock", f"heater violations={len(bad_heat)}, agitator violations={len(bad_agit)}",
                not bad_heat and not bad_agit)


def oq05_stop():
    r = Rig()
    r.pulse("start")
    r.run(600, until=lambda x: x.c.state == HEAT)
    r.run(10)
    r.pulse("stop")
    o = r.log[-1][6]
    return _res("OQ-05", "Operator Stop during heating gives a controlled stop to IDLE",
                "state IDLE, valves/agitator/heater all off", f"state={r.c.state}, heater={o.heater_pct}, agit={o.agitator}",
                r.c.state == IDLE and not o.v_in and not o.v_out and not o.agitator and o.heater_pct == 0.0)


def oq06_estop():
    r = Rig()
    r.pulse("start")
    r.run(30)
    r.estop_ok = False
    r.run(1)
    o = r.log[-1][6]
    in_estop = r.c.state == ESTOP and not (o.v_in or o.v_out or o.agitator) and o.heater_pct == 0.0
    r.start = True
    r.run(5)
    r.start = False
    still = r.c.state == ESTOP
    r.estop_ok = True
    r.run(2)
    still2 = r.c.state == ESTOP          # healthy again but not yet reset
    r.pulse("ack")
    return _res("OQ-06", "Emergency stop drops all outputs; restart needs E-stop healthy AND operator reset",
                "ESTOP with all outputs off, Start ignored, stays ESTOP until Ack, then IDLE",
                f"in_estop={in_estop}, start_ignored={still}, held_until_ack={still2}, final={r.c.state}",
                in_estop and still and still2 and r.c.state == IDLE)


def _fault_run(plant, expected_alarm, expect_state=FAULT, secs=900, setup=None):
    r = Rig(plant)
    if setup:
        setup(r)
    r.pulse("start")
    r.run(secs, until=lambda x: x.c.state == FAULT)
    o = r.log[-1][6]
    safe = (not o.v_in and not o.v_out and not o.agitator and o.heater_pct == 0.0 and o.horn)
    ok = r.c.state == FAULT and r.c.first_out == expected_alarm and safe
    return r, ok, safe


def oq07_fill_timeout():
    r, ok, safe = _fault_run(Plant(q_in=0.2), A_FILL_TMO)
    return _res("OQ-07", "Fill timeout (inlet flow blocked) raises alarm A04 and drives outputs safe",
                "FAULT, first-out = A04, all outputs off, horn on",
                f"state={r.c.state}, first_out={r.c.first_out}, safe={safe}, t={r.t:.0f}s", ok)


def oq08_heat_timeout():
    r, ok, safe = _fault_run(Plant(heater_kw=5.0), A_HEAT_TMO)
    return _res("OQ-08", "Heat-up timeout (heater degraded) raises alarm A05",
                "FAULT, first-out = A05, outputs safe", f"state={r.c.state}, first_out={r.c.first_out}, safe={safe}", ok)


def oq09_overtemp():
    r, ok, safe = _fault_run(Plant(heater_stuck_on=True), A_OVERTEMP)
    return _res("OQ-09", "Over-temperature (heater stuck on) raises alarm A03 at 75 degC",
                "FAULT, first-out = A03, controller outputs off", f"state={r.c.state}, first_out={r.c.first_out}, temp={r.pl.temp:.1f}, safe={safe}", ok)


def oq10_high_high_level():
    r, ok, safe = _fault_run(Plant(v_in_stuck_open=True), A_HH_LEVEL)
    return _res("OQ-10", "High-high level (inlet valve stuck open) raises alarm A02 at 95%",
                "FAULT, first-out = A02, outputs safe", f"state={r.c.state}, first_out={r.c.first_out}, level={r.pl.level:.1f}, safe={safe}", ok)


def oq11_drain_timeout():
    r, ok, safe = _fault_run(Plant(q_out=0.0), A_DRAIN_TMO)
    return _res("OQ-11", "Drain timeout (outlet blocked) raises alarm A06",
                "FAULT, first-out = A06, outputs safe", f"state={r.c.state}, first_out={r.c.first_out}, safe={safe}", ok)


def oq12_low_level_heating():
    r = Rig()
    r.pulse("start")
    r.run(600, until=lambda x: x.c.state == HEAT)
    r.pl.leak = 0.8                      # leak develops once heating has started
    r.run(300, until=lambda x: x.c.state == FAULT)
    o = r.log[-1][6]
    safe = (not o.v_in and not o.v_out and not o.agitator and o.heater_pct == 0.0 and o.horn)
    ok = r.c.state == FAULT and r.c.first_out == A_LOW_LEVEL and safe
    return _res("OQ-12", "Low level while heating (leak) raises alarm A07 (dry-fire protection)",
                "FAULT, first-out = A07, heater off", f"state={r.c.state}, first_out={r.c.first_out}, level={r.pl.level:.1f}, safe={safe}", ok)


def oq13_sensor_fault():
    r = Rig()
    r.pulse("start")
    r.run(20)
    r.pl.temp_sensor_override = -50.0   # open-circuit style reading
    r.run(1)
    o = r.log[-1][6]
    ok = r.c.state == FAULT and r.c.first_out == A_SENSOR and not o.v_in and o.heater_pct == 0.0
    return _res("OQ-13", "Implausible sensor reading (-50 degC) raises alarm A01 and stops the batch",
                "FAULT, first-out = A01, outputs off", f"state={r.c.state}, first_out={r.c.first_out}", ok)


def oq14_ack_logic():
    r = Rig(Plant(heater_stuck_on=True))
    r.pulse("start")
    r.run(900, until=lambda x: x.c.state == FAULT)
    r.pl.heater_stuck_on = False
    r.pl.temp = 90.0                      # still above the alarm limit
    r.pulse("ack")
    # Check every scan of the pulse, not just the end: a wrong reset would drop to IDLE for
    # one scan and then re-fault on the next, which a check at the end alone would miss.
    blocked = all(entry[1] == FAULT for entry in r.log[-2:])
    r.run(300, until=lambda x: x.pl.temp < 70.0)
    r.pulse("ack")
    return _res("OQ-14", "Alarm reset is refused while the cause is still present and accepted once cleared",
                "FAULT after early Ack, IDLE and alarm word 0 after second Ack",
                f"blocked={blocked}, state={r.c.state}, alarms={r.c.alarm_word}",
                blocked and r.c.state == IDLE and r.c.alarm_word == 0 and r.c.first_out == 0)


def oq15_first_out():
    c = Controller(Params())
    c.step(DT, False, False, True, False, 96.0, 20.0)     # high-high level first
    first = c.first_out
    c.step(DT, False, False, True, False, 96.0, 80.0)     # over-temperature arrives later
    ok = first == A_HH_LEVEL and c.first_out == A_HH_LEVEL and c.alarm_word == ((1 << 1) | (1 << 2))
    return _res("OQ-15", "First-out indication keeps the original cause when later alarms follow",
                "first-out stays A02, alarm word has A02 and A03 latched",
                f"first_out={c.first_out}, alarm_word={c.alarm_word:#09b}", ok)


def oq16_no_pi_windup():
    r = Rig(Plant(heater_kw=5.0), Params(t_heat_max=1e6))
    r.pulse("start")
    r.run(500)                            # heater saturated at 100% for a long time
    integ = r.c.integ
    return _res("OQ-16", "PI integrator does not wind up while the heater is saturated",
                "integrator stays bounded (< 500)", f"integrator = {integ:.1f}", integ < 500.0)


def oq17_estop_keeps_alarms():
    c = Controller(Params())
    c.step(DT, False, False, True, False, 96.0, 20.0)     # high-high level -> FAULT, first-out A02
    c.step(DT, False, False, False, False, 96.0, 20.0)    # E-stop pressed during the fault
    c.step(DT, False, False, True, False, 96.0, 20.0)     # E-stop released
    c.step(DT, False, False, True, True, 96.0, 20.0)      # Ack: leaves ESTOP
    back_to_fault = c.state == FAULT and c.first_out == A_HH_LEVEL
    c.step(DT, False, False, True, False, 96.0, 20.0)
    c.step(DT, False, False, True, True, 96.0, 20.0)      # Ack while level still high: refused
    refused = c.state == FAULT
    c.step(DT, False, False, True, False, 50.0, 20.0)
    c.step(DT, False, False, True, True, 50.0, 20.0)      # cause cleared: reset accepted
    cleared = c.state == IDLE and c.alarm_word == 0 and c.first_out == 0
    c.step(DT, False, False, True, False, 50.0, 80.0)     # a new, different fault
    new_first = c.first_out
    ok = back_to_fault and refused and cleared and new_first == A_OVERTEMP
    return _res("OQ-17", "E-stop during a fault does not clear latched alarms or first-out",
                "Ack after E-stop returns to FAULT (A02 kept), reset refused while cause present, next fault first-out A03",
                f"back_to_fault={back_to_fault}, refused={refused}, cleared={cleared}, new_first_out={new_first}", ok)


ALL = [oq01_full_cycle, oq02_hold_time, oq03_start_edge, oq04_interlocks, oq05_stop, oq06_estop,
       oq07_fill_timeout, oq08_heat_timeout, oq09_overtemp, oq10_high_high_level, oq11_drain_timeout,
       oq12_low_level_heating, oq13_sensor_fault, oq14_ack_logic, oq15_first_out, oq16_no_pi_windup, oq17_estop_keeps_alarms]
