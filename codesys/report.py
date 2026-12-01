"""Write docs/CODESYS_OQ_results.md from the files build_and_test.py left in codesys/out/."""
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "sim"))
import oq_scenarios  # noqa: E402  (for the test names and expected results)

# what PRG_OQ stores in GVL_OQ.Val[k, 1..n]
LABELS = {
    1: ["ok", "batches", "alarm word", "level %", "peak degC", "t s"],
    2: ["hold s"],
    3: ["batches", "state"],
    4: ["heater violations", "agitator violations"],
    5: ["state", "heater %", "agitator"],
    6: ["in_estop", "start_ignored", "held_until_ack", "final state"],
    **{k: ["state", "first_out", "safe", "t s", "temp degC", "level %"] for k in range(7, 12)},
    12: ["state", "first_out", "level %", "safe"],
    13: ["state", "first_out"],
    14: ["blocked", "state", "alarm word"],
    15: ["first_out", "alarm word"],
    16: ["integrator"],
    17: ["back_to_fault", "refused", "first_out after new fault"],
}


def num(s):
    s = s.split("#")[-1]
    return float(s) if re.match(r"^-?[\d.eE+-]+$", s) else s


def fmt(v):
    return str(int(v)) if isinstance(v, float) and v == int(v) else (f"{v:.2f}" if isinstance(v, float) else v)


def main():
    raw = open(os.path.join(HERE, "out", "oq_raw.txt")).read().splitlines()
    log = open(os.path.join(HERE, "out", "build_log.txt")).read()
    build = re.search(r"BUILD errors=(\d+) warnings=(\d+)", log)
    device = re.search(r"device (.+)", log).group(1)
    info = {}
    rows = []
    for line in raw:
        if "=" in line and "|" not in line:
            k, v = line.split("=", 1)
            info[k] = v
            continue
        parts = line.split("|")
        k, done, passed, vals = int(parts[0]), parts[1], parts[2], [num(x) for x in parts[3:]]
        labels = LABELS[k]
        if k == 17:
            vals = [vals[0], vals[1], vals[3]]
        actual = ", ".join(f"{lab}={fmt(v)}" for lab, v in zip(labels, vals))
        rows.append((k, done == "TRUE", passed == "TRUE", actual))
    n_pass = sum(1 for r in rows if r[1] and r[2])
    scen = {f.__name__: f for f in oq_scenarios.ALL}
    names = [f.__doc__ for f in oq_scenarios.ALL]  # noqa: F841 (kept for clarity)
    py = [f() for f in oq_scenarios.ALL]           # id, description, expected (from the Python run)

    lines = [
        "# OQ results - CODESYS runtime",
        "",
        f"Run date: {datetime.date.today().isoformat()}  |  CODESYS V3.5 SP22 Patch 4  |  Device: {device}, simulation mode",
        "",
        "Source: `codesys/src/*.st`, built and run headless by `codesys/run.ps1` (`build_and_test.py` inside CODESYS).",
        "Each scenario runs in `PRG_OQ` on the runtime, scan by scan with CycleTime 0.1 s, faster than real time;",
        "see `codesys/src/PRG_OQ.st` for the exact steps, which mirror `sim/oq_scenarios.py`.",
        "",
        f"**Build: {build.group(1)} errors, {build.group(2)} warnings.**  ",
        f"**Result: {n_pass} of {len(rows)} OQ scenarios passed on the CODESYS runtime.**",
        "",
        f"Real-time check (MainTask 100 ms, PLC_PRG): 5 s after Start, state={num(info.get('rt_state', '?'))}, "
        f"level={fmt(num(info.get('rt_level', '?')))} %, inlet valve={info.get('rt_vin', '?')}.",
        "",
        "| ID | Test | Expected | Actual (CODESYS) | Result |",
        "|----|------|----------|------------------|--------|",
    ]
    for (k, done, passed, actual), (i, d, e, _, _) in zip(rows, py):
        lines.append(f"| {i} | {d} | {e} | {actual} | {'PASS' if done and passed else 'FAIL'} |")
    lines += ["", "Not covered: real I/O, real-time jitter, and a physical vessel. The plant is the same simplified model as `sim/plant.py`.", ""]
    with open(os.path.join(ROOT, "docs", "CODESYS_OQ_results.md"), "w") as fh:
        fh.write("\n".join(lines))
    print("\n".join(lines[8:12]))
    return 0 if n_pass == len(rows) and build.group(1) == "0" else 1


if __name__ == "__main__":
    sys.exit(main())
