"""Simple first-order model of the jacketed batch vessel (for logic testing only)."""
from dataclasses import dataclass


@dataclass
class Plant:
    level: float = 0.0          # %
    temp: float = 20.0          # degC
    t_amb: float = 20.0
    q_in: float = 1.0           # %/s with inlet valve open
    q_out: float = 1.5          # %/s with outlet valve open
    leak: float = 0.0           # %/s unplanned loss
    heater_kw: float = 100.0    # degC*capacity/s at 100% output
    loss: float = 0.3
    # fault injection
    v_in_stuck_open: bool = False
    heater_stuck_on: bool = False
    level_sensor_override: float = None
    temp_sensor_override: float = None

    def step(self, dt: float, v_in: bool, v_out: bool, heater_pct: float) -> None:
        if self.v_in_stuck_open:
            v_in = True
        if self.heater_stuck_on:
            heater_pct = 100.0
        flow = (self.q_in if v_in else 0.0) - (self.q_out if v_out else 0.0) - self.leak
        self.level = min(100.0, max(0.0, self.level + flow * dt))
        cap = 20.0 + 1.0 * self.level  # thermal capacity grows with contents
        dtemp = (self.heater_kw * heater_pct / 100.0 - self.loss * (self.temp - self.t_amb)) / cap
        self.temp += dtemp * dt

    @property
    def level_reading(self) -> float:
        return self.level if self.level_sensor_override is None else self.level_sensor_override

    @property
    def temp_reading(self) -> float:
        return self.temp if self.temp_sensor_override is None else self.temp_sensor_override
