"""Reference model of the batch reactor sequence controller.

This is a line-for-line behavioural twin of plc/FB_BatchReactor.scl. It exists so the
control logic can be exercised against a simulated plant before it is loaded into
TIA Portal / PLCSIM. One call to step() is one PLC scan.
"""
from dataclasses import dataclass, field

# States
IDLE, FILL, HEAT, HOLD, DRAIN, FAULT, ESTOP = 0, 10, 20, 30, 40, 90, 99

# Alarm codes (also the bit index + 1 in the alarm word)
A_SENSOR, A_HH_LEVEL, A_OVERTEMP, A_FILL_TMO, A_HEAT_TMO, A_DRAIN_TMO, A_LOW_LEVEL = range(1, 8)


@dataclass
class Params:
    lvl_fill_target: float = 80.0   # % - end of fill
    lvl_drain_low: float = 5.0      # % - end of drain
    lvl_min_heat: float = 20.0      # % - heater interlock (dry-fire protection)
    lvl_min_agit: float = 15.0      # % - agitator interlock
    lvl_hh: float = 95.0            # % - high-high level alarm
    temp_sp: float = 60.0           # degC
    temp_band: float = 2.0          # degC - "at temperature" band
    temp_hi: float = 75.0           # degC - over-temperature alarm
    hold_time: float = 30.0         # s
    t_fill_max: float = 120.0       # s
    t_heat_max: float = 300.0       # s
    t_drain_max: float = 120.0      # s
    kp: float = 6.0
    ki: float = 0.05
    # sensor plausibility limits
    lvl_lo_valid: float = -2.0
    lvl_hi_valid: float = 102.0
    temp_lo_valid: float = -5.0
    temp_hi_valid: float = 110.0


@dataclass
class Outputs:
    v_in: bool = False
    v_out: bool = False
    agitator: bool = False
    heater_pct: float = 0.0
    horn: bool = False


@dataclass
class Controller:
    p: Params = field(default_factory=Params)
    state: int = IDLE
    alarm_word: int = 0
    first_out: int = 0
    batch_count: int = 0
    state_time: float = 0.0
    integ: float = 0.0
    _start_prev: bool = False
    _ack_prev: bool = False
    out: Outputs = field(default_factory=Outputs)

    # ---- helpers -------------------------------------------------------
    def _enter(self, new_state: int) -> None:
        self.state = new_state
        self.state_time = 0.0
        if new_state in (HEAT,):
            self.integ = 0.0

    def _alarm_conditions(self, level: float, temp: float, dt: float) -> list:
        p = self.p
        active = []
        if (level < p.lvl_lo_valid or level > p.lvl_hi_valid or
                temp < p.temp_lo_valid or temp > p.temp_hi_valid):
            active.append(A_SENSOR)
            return active  # readings untrusted: do not evaluate process alarms
        if level >= p.lvl_hh:
            active.append(A_HH_LEVEL)
        if temp >= p.temp_hi:
            active.append(A_OVERTEMP)
        if self.state == FILL and self.state_time >= p.t_fill_max:
            active.append(A_FILL_TMO)
        if self.state == HEAT and self.state_time >= p.t_heat_max:
            active.append(A_HEAT_TMO)
        if self.state == DRAIN and self.state_time >= p.t_drain_max:
            active.append(A_DRAIN_TMO)
        if self.state in (HEAT, HOLD) and level < p.lvl_min_heat:
            active.append(A_LOW_LEVEL)
        return active

    def _outputs_off(self) -> None:
        self.out = Outputs(horn=self.out.horn)

    # ---- one PLC scan --------------------------------------------------
    def step(self, dt: float, start_pb: bool, stop_pb: bool, estop_ok: bool,
             ack_pb: bool, level: float, temp: float) -> Outputs:
        p = self.p
        start_edge = start_pb and not self._start_prev
        ack_edge = ack_pb and not self._ack_prev
        self._start_prev, self._ack_prev = start_pb, ack_pb
        self.state_time += dt

        # Emergency stop has highest priority (hard-wired NC contact, TRUE = healthy)
        if not estop_ok:
            if self.state != ESTOP:
                self._enter(ESTOP)
            self._outputs_off()
            self.out.horn = False
            return self.out
        if self.state == ESTOP:
            if ack_edge:
                # Alarms latched before the E-stop must still go through the normal
                # alarm reset (refused while the cause is present), so return to FAULT.
                self._enter(FAULT if self.alarm_word else IDLE)
            self._outputs_off()
            return self.out

        # Alarm detection (latched, first-out)
        active = self._alarm_conditions(level, temp, dt)
        if active and self.state not in (FAULT,):
            if self.alarm_word == 0:
                self.first_out = active[0]
            for a in active:
                self.alarm_word |= 1 << (a - 1)
            self._enter(FAULT)
        elif active and self.state == FAULT:
            for a in active:
                self.alarm_word |= 1 << (a - 1)

        if self.state == FAULT:
            self._outputs_off()
            self.out.horn = True
            if ack_edge and not active:
                self.alarm_word = 0
                self.first_out = 0
                self.out.horn = False
                self._enter(IDLE)
            return self.out

        # Operator stop: controlled stop to IDLE, vessel contents retained
        if stop_pb and self.state in (FILL, HEAT, HOLD, DRAIN):
            self._enter(IDLE)

        o = Outputs()
        if self.state == IDLE:
            if start_edge:
                self._enter(FILL)
        if self.state == FILL:
            o.v_in = True
            if level >= p.lvl_fill_target:
                o.v_in = False
                self._enter(HEAT)
        if self.state == HEAT:
            if temp >= p.temp_sp - p.temp_band:
                self._enter(HOLD)
        if self.state in (HEAT, HOLD):
            err = p.temp_sp - temp
            u = p.kp * err + self.integ
            u_sat = min(100.0, max(0.0, u))
            if u == u_sat:  # conditional anti-windup
                self.integ += p.ki * err * dt
            o.heater_pct = u_sat
            if self.state == HOLD and self.state_time >= p.hold_time:
                self._enter(DRAIN)
                o.heater_pct = 0.0
        if self.state == DRAIN:
            o.v_out = True
            o.heater_pct = 0.0
            if level <= p.lvl_drain_low:
                o.v_out = False
                self.batch_count += 1
                self._enter(IDLE)

        # Equipment interlocks, applied last so no state can bypass them
        o.agitator = (self.state in (FILL, HEAT, HOLD, DRAIN)) and level >= p.lvl_min_agit
        if level < p.lvl_min_heat or not o.agitator:
            o.heater_pct = 0.0
        o.horn = False
        self.out = o
        return o
