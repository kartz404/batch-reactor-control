"""Run the OQ scenarios against the SCL source (plc/*.scl) instead of the Python twin.

The scenarios in oq_scenarios.py are reused unchanged: Controller and Plant are swapped for
adapters that execute FB_BatchReactor and FC_PlantModel through scl_interp.py (32-bit REAL).
It also checks that the SCL defaults equal the Python defaults, compares the nominal batch
trace between the two models, and runs one full batch through OB30 + the data blocks.

This is a behavioural cross-check of the SCL text, NOT a TIA Portal compile.
Writes docs/SCL_cross_check.md.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import controller as pyc  # noqa: E402
import oq_scenarios as oq  # noqa: E402
import plant as pyp  # noqa: E402
from scl_interp import Program  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
PLC = os.path.join(ROOT, "plc")
SOURCES = ["UDT_Plant.udt", "FB_BatchReactor.scl", "FC_PlantModel.scl", "DB_Sim.db", "OB30_Cyclic100ms.scl"]

# Python Params field -> FB_BatchReactor input (adjustable parameters)
PARAM_INPUTS = {
    "lvl_fill_target": "lvlfilltarget", "lvl_drain_low": "lvldrainlow", "lvl_min_heat": "lvlminheat",
    "lvl_min_agit": "lvlminagit", "lvl_hh": "lvlhh", "temp_sp": "tempsp", "temp_band": "tempband",
    "temp_hi": "temphi", "hold_time": "holdtime", "t_fill_max": "tfillmax", "t_heat_max": "theatmax",
    "t_drain_max": "tdrainmax", "kp": "kp", "ki": "ki",
}
# Python Params field -> FB_BatchReactor VAR CONSTANT (fixed in the SCL)
PARAM_CONSTS = {"lvl_lo_valid": "lvl_lo_valid", "lvl_hi_valid": "lvl_hi_valid",
                "temp_lo_valid": "temp_lo_valid", "temp_hi_valid": "temp_hi_valid"}
# Python Plant field -> UDT_Plant member
PLANT_FIELDS = {"level": "level", "temp": "temp", "t_amb": "tamb", "q_in": "qin", "q_out": "qout",
                "leak": "leak", "heater_kw": "heaterkw", "loss": "loss",
                "v_in_stuck_open": "vinstuckopen", "heater_stuck_on": "heaterstuckon"}


def load_program():
    return Program().load(*[os.path.join(PLC, f) for f in SOURCES])


class SclController:
    """Same interface as controller.Controller, but each step() runs FB_BatchReactor."""

    def __init__(self, p=None):
        p = p or pyc.Params()
        self.prog = load_program()
        self.inst = self.prog.instantiate(("NAMED", "fb_batchreactor"))
        for field, name in PARAM_INPUTS.items():
            self.inst[name] = type(self.inst[name])(getattr(p, field))
        for field, name in PARAM_CONSTS.items():
            if abs(float(self.inst[name]) - getattr(p, field)) > 1e-6:
                raise ValueError(f"{field} is a constant in the SCL and cannot be changed to {getattr(p, field)}")
        self.out = pyc.Outputs()

    def step(self, dt, start_pb, stop_pb, estop_ok, ack_pb, level, temp):
        self.prog.call(self.inst, {"startpb": start_pb, "stoppb": stop_pb, "estopok": estop_ok,
                                   "ackpb": ack_pb, "level": level, "temp": temp, "cycletime": dt})
        i = self.inst
        self.out = pyc.Outputs(v_in=i["vin"], v_out=i["vout"], agitator=i["agitator"],
                               heater_pct=float(i["heaterpct"]), horn=i["horn"])
        return self.out

    state = property(lambda s: s.inst["state"])
    alarm_word = property(lambda s: s.inst["alarmword"])
    first_out = property(lambda s: s.inst["firstout"])
    batch_count = property(lambda s: s.inst["batchcount"])
    integ = property(lambda s: float(s.inst["integ"]))


class SclPlant:
    """Same interface as plant.Plant, but each step() runs FC_PlantModel."""

    def __init__(self, **kw):
        object.__setattr__(self, "prog", load_program())
        object.__setattr__(self, "data", self.prog.instantiate(("NAMED", "udt_plant")))
        for k, v in kw.items():
            setattr(self, k, v)

    def __getattr__(self, name):
        if name in PLANT_FIELDS:
            v = self.data[PLANT_FIELDS[name]]
            return v if isinstance(v, bool) else float(v)
        if name in ("level_sensor_override", "temp_sensor_override"):
            pre = name.split("_")[0]
            return float(self.data[pre + "override"]) if self.data[pre + "overrideen"] else None
        raise AttributeError(name)

    def __setattr__(self, name, value):
        if name in PLANT_FIELDS:
            self.data[PLANT_FIELDS[name]] = type(self.data[PLANT_FIELDS[name]])(value)
        elif name in ("level_sensor_override", "temp_sensor_override"):
            pre = name.split("_")[0]
            self.data[pre + "overrideen"] = value is not None
            if value is not None:
                self.data[pre + "override"] = type(self.data[pre + "override"])(value)
        else:
            raise AttributeError(name)

    def step(self, dt, v_in, v_out, heater_pct):
        self.prog.call("fc_plantmodel", {"vin": v_in, "vout": v_out, "heaterpct": heater_pct,
                                         "cycletime": dt, "plant": self.data})

    @property
    def level_reading(self):
        o = self.level_sensor_override
        return self.level if o is None else o

    @property
    def temp_reading(self):
        o = self.temp_sensor_override
        return self.temp if o is None else o


def check_defaults():
    """SCL default values must equal the Python defaults (keeps the two models in sync)."""
    prog = load_program()
    fb = prog.instantiate(("NAMED", "fb_batchreactor"))
    udt = prog.instantiate(("NAMED", "udt_plant"))
    p, pl = pyc.Params(), pyp.Plant()
    diffs = []
    for field, name in {**PARAM_INPUTS, **PARAM_CONSTS}.items():
        if abs(float(fb[name]) - getattr(p, field)) > 1e-6:
            diffs.append(f"Params.{field}={getattr(p, field)} vs FB {name}={fb[name]}")
    for field, name in PLANT_FIELDS.items():
        if abs(float(udt[name]) - float(getattr(pl, field))) > 1e-6:
            diffs.append(f"Plant.{field}={getattr(pl, field)} vs UDT {name}={udt[name]}")
    return diffs


def run_scenarios():
    saved = oq.Controller, oq.Plant
    oq.Controller, oq.Plant = SclController, SclPlant
    try:
        return [f() for f in oq.ALL]
    finally:
        oq.Controller, oq.Plant = saved


def compare_nominal_trace():
    """Run the nominal batch on both models; return the largest differences."""
    def trace(ctrl_cls, plant_cls):
        saved = oq.Controller, oq.Plant
        oq.Controller, oq.Plant = ctrl_cls, plant_cls
        try:
            r = oq.Rig()
            r.pulse("start")
            r.run(600, until=lambda x: x.c.batch_count == 1)
            return r.log
        finally:
            oq.Controller, oq.Plant = saved
    a, b = trace(pyc.Controller, pyp.Plant), trace(SclController, SclPlant)
    n = min(len(a), len(b))
    return {
        "scans_python": len(a), "scans_scl": len(b),
        "state_mismatch_scans": sum(1 for i in range(n) if a[i][1] != b[i][1]),
        "max_level_diff": max(abs(a[i][2] - b[i][2]) for i in range(n)),
        "max_temp_diff": max(abs(a[i][3] - b[i][3]) for i in range(n)),
        "max_heater_diff": max(abs(a[i][4] - b[i][4]) for i in range(n)),
    }


def run_ob30_batch():
    """One nominal batch through OB30, the data blocks and the test log, as PLCSIM would run it."""
    prog = load_program()
    hmi, d, i = prog.G["db_hmi"], prog.G["db_plant"], prog.G["idb_reactor"]
    for k in range(6000):
        hmi["startpb"] = k in (2, 3)
        prog.run_ob("ob30_cyclic100ms")
        if i["batchcount"] == 1:
            break
    return {"seconds": round((k + 1) * 0.1, 1), "state": i["state"], "batches": i["batchcount"],
            "alarm_word": i["alarmword"], "peak_temp": round(float(d["peaktemp"]), 2),
            "hold_s": round(float(d["holdseconds"]), 2), "heater_viol": d["heaterviol"],
            "agit_viol": d["agitviol"], "level": round(float(d["plant"]["level"]), 2)}


def main():
    diffs = check_defaults()
    rows = run_scenarios()
    passed = sum(r[4] for r in rows)
    tr = compare_nominal_trace()
    ob = run_ob30_batch()
    ob_ok = (ob["batches"] == 1 and ob["alarm_word"] == 0 and 58 <= ob["peak_temp"] <= 64
             and 29.5 <= ob["hold_s"] <= 30.5 and ob["heater_viol"] == 0 and ob["agit_viol"] == 0)
    lines = [
        "# SCL cross-check - OQ scenarios run on the SCL source",
        "",
        f"Run date: {datetime.date.today().isoformat()}  |  Scan time 100 ms  |  Target: plc/*.scl executed by sim/scl_interp.py (REAL = 32-bit float)",
        "",
        "> **What this is:** the same OQ scenarios as `OQ_results.md`, but the controller and plant are the SCL blocks",
        "> (`FB_BatchReactor`, `FC_PlantModel`) run by a small interpreter written for this repo. It shows the SCL text",
        "> behaves like the Python reference model. **It is not a TIA Portal compile and not a PLCSIM run**: Siemens type",
        "> checking, instruction signatures and the real CPU have not been exercised. See `TIA_Portal_Setup.md`.",
        "",
        f"**Result: {passed} of {len(rows)} scenarios passed on the SCL source.**",
        "",
        f"Default values, SCL vs Python: {'identical' if not diffs else 'DIFFERENT: ' + '; '.join(diffs)}",
        "",
        "Nominal batch, SCL vs Python, scan by scan: "
        f"{tr['scans_scl']} vs {tr['scans_python']} scans, {tr['state_mismatch_scans']} scans with a different state, "
        f"max difference level {tr['max_level_diff']:.4f} %, temperature {tr['max_temp_diff']:.4f} degC, heater {tr['max_heater_diff']:.4f} %.",
        "",
        f"Full batch through OB30 + DB_Plant/DB_Hmi/iDB_Reactor: {'PASS' if ob_ok else 'FAIL'} ({ob})",
        "",
        "| ID | Test | Expected | Actual (SCL) | Result |",
        "|----|------|----------|--------------|--------|",
    ]
    for i, desc, e, a, ok in rows:
        lines.append(f"| {i} | {desc} | {e} | {a} | {'PASS' if ok else 'FAIL'} |")
    lines.append("")
    with open(os.path.join(ROOT, "docs", "SCL_cross_check.md"), "w") as fh:
        fh.write("\n".join(lines))
    print("\n".join(lines[10:17]))
    for r in rows:
        if not r[4]:
            print("FAIL", r)
    return 0 if (passed == len(rows) and not diffs and ob_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
