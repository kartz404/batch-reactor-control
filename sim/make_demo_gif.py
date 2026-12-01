"""Animated GIF of one nominal batch: a simple vessel mimic plus trends.

The data comes from the SCL blocks (OB30 -> FB_BatchReactor -> FC_PlantModel) run by
sim/scl_interp.py, so the picture shows the SCL logic, but it is NOT a PLCSIM or WinCC
recording. Writes docs/demo_batch.gif.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from scl_cross_check import load_program  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
STATE_TEXT = {0: "IDLE", 10: "FILL", 20: "HEAT", 30: "HOLD", 40: "DRAIN", 90: "FAULT", 99: "ESTOP"}


def record():
    prog = load_program()
    hmi, d, i = prog.G["db_hmi"], prog.G["db_plant"], prog.G["idb_reactor"]
    log = []
    for k in range(2500):
        hmi["startpb"] = k in (20, 21)          # operator presses Start at t = 2 s
        prog.run_ob("ob30_cyclic100ms")
        log.append(dict(t=(k + 1) * 0.1, state=i["state"], level=float(d["plant"]["level"]),
                        temp=float(d["plant"]["temp"]), heater=float(i["heaterpct"]),
                        vin=i["vin"], vout=i["vout"], agit=i["agitator"], batches=i["batchcount"]))
        if i["batchcount"] == 1 and k > 50:
            break
    for _ in range(30):                          # a few seconds of IDLE at the end
        prog.run_ob("ob30_cyclic100ms")
        log.append(dict(log[-1], t=log[-1]["t"] + 0.1))
    return log


def main():
    log = record()
    frames = list(range(0, len(log), 20)) + [len(log) - 1]   # one frame per 2 s of process time
    t = [e["t"] for e in log]

    fig = plt.figure(figsize=(9, 4.8))
    gs = fig.add_gridspec(3, 2, width_ratios=[1, 1.6])
    ax_v = fig.add_subplot(gs[:, 0])
    ax_l, ax_t, ax_h = (fig.add_subplot(gs[r, 1]) for r in range(3))
    fig.suptitle("Batch reactor: one nominal batch (SCL blocks run in software simulation, not PLCSIM)", fontsize=9)

    ax_v.set_xlim(0, 10); ax_v.set_ylim(0, 12); ax_v.axis("off")
    ax_v.add_patch(Rectangle((3, 2), 4, 8, fill=False, lw=2))
    liquid = ax_v.add_patch(Rectangle((3, 2), 4, 0, color="tab:blue", alpha=0.6))
    vin = ax_v.add_patch(Rectangle((1.2, 10.3), 1.2, 0.6))
    vout = ax_v.add_patch(Rectangle((4.4, 0.8), 1.2, 0.6))
    ax_v.plot([0.5, 3.2], [10.6, 10.6], c="grey"); ax_v.plot([5, 5], [0.2, 2], c="grey")
    ax_v.text(1.8, 11.2, "XV-101", ha="center", fontsize=7); ax_v.text(6.2, 1.0, "XV-102", fontsize=7)
    agit, = ax_v.plot([5, 5], [3, 9], lw=3)
    heater = ax_v.add_patch(Rectangle((2.6, 2.5), 0.3, 5))
    txt = ax_v.text(5, 11.4, "", ha="center", fontsize=10, weight="bold")
    info = ax_v.text(0.2, -0.2, "", fontsize=8, family="monospace", va="bottom")

    for ax, key, lab, col in ((ax_l, "level", "Level %", "tab:blue"), (ax_t, "temp", "Temp degC", "tab:red"),
                              (ax_h, "heater", "Heater %", "tab:orange")):
        ax.plot(t, [e[key] for e in log], c=col, alpha=0.2)
        ax.set_ylabel(lab, fontsize=8); ax.tick_params(labelsize=7); ax.set_xlim(0, t[-1])
    ax_t.axhline(60, ls="--", c="grey", lw=0.8)
    ax_h.set_xlabel("Time (s)", fontsize=8)
    lines = [ax.plot([], [], c=c)[0] for ax, c in ((ax_l, "tab:blue"), (ax_t, "tab:red"), (ax_h, "tab:orange"))]
    fig.tight_layout(rect=(0, 0, 1, 0.95))

    def on(c):
        return "tab:green" if c else "lightgrey"

    def draw(n):
        e = log[n]
        liquid.set_height(8 * e["level"] / 100)
        liquid.set_color(plt.cm.coolwarm(min(1, max(0, (e["temp"] - 15) / 55))))
        vin.set_color(on(e["vin"])); vout.set_color(on(e["vout"])); agit.set_color(on(e["agit"]))
        heater.set_color("tab:orange" if e["heater"] > 0 else "lightgrey")
        txt.set_text(STATE_TEXT.get(e["state"], "?"))
        info.set_text(f"t={e['t']:5.1f}s  L={e['level']:5.1f}%\nT={e['temp']:5.1f}C  H={e['heater']:5.1f}%\nbatches={e['batches']}")
        for ln, key in zip(lines, ("level", "temp", "heater")):
            ln.set_data(t[:n + 1], [x[key] for x in log[:n + 1]])
        return []

    anim = FuncAnimation(fig, draw, frames=frames, blit=False)
    out = os.path.join(ROOT, "docs", "demo_batch.gif")
    anim.save(out, writer=PillowWriter(fps=12))
    print("written", out, len(frames), "frames")


if __name__ == "__main__":
    main()
