"""Run all OQ scenarios, write docs/OQ_results.md and a trace plot of the nominal batch."""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import oq_scenarios as oq  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    rows, passed = [], 0
    for f in oq.ALL:
        r = f()
        rows.append(r)
        passed += r[4]
    lines = [
        "# OQ results - reference model run",
        "",
        f"Run date: {datetime.date.today().isoformat()}  |  Scan time 100 ms  |  Target: sim/controller.py (reference model of plc/FB_BatchReactor.scl)",
        "",
        f"**Result: {passed} of {len(rows)} scenarios passed.**",
        "",
        "| ID | Test | Expected | Actual | Result |",
        "|----|------|----------|--------|--------|",
    ]
    for i, d, e, a, ok in rows:
        lines.append(f"| {i} | {d} | {e} | {a} | {'PASS' if ok else 'FAIL'} |")
    lines += ["", "These results are from the Python reference model. The same table must be repeated against the SCL block in PLCSIM (see docs/TIA_Portal_Setup.md); the 'PLCSIM actual' column in docs/OQ_protocol.md is left for that run.", ""]
    with open(os.path.join(ROOT, "docs", "OQ_results.md"), "w") as fh:
        fh.write("\n".join(lines))
    print("\n".join(lines[:6]))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        r = oq.Rig()
        r.pulse("start")
        r.run(600, until=lambda x: x.c.batch_count == 1)
        t = [l[0] for l in r.log]
        fig, ax = plt.subplots(3, 1, figsize=(8, 6), sharex=True)
        ax[0].plot(t, [l[2] for l in r.log]); ax[0].set_ylabel("Level (%)")
        ax[1].plot(t, [l[3] for l in r.log], color="tab:red"); ax[1].axhline(60, ls="--", c="grey"); ax[1].set_ylabel("Temp (degC)")
        ax[2].plot(t, [l[4] for l in r.log], color="tab:orange"); ax[2].set_ylabel("Heater (%)"); ax[2].set_xlabel("Time (s)")
        ax[0].set_title("Nominal batch: fill, heat, hold, drain (reference model)")
        fig.tight_layout()
        fig.savefig(os.path.join(ROOT, "docs", "nominal_batch.png"), dpi=130)
        print("plot written")
    except Exception as exc:  # plotting is optional
        print("plot skipped:", exc)
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
