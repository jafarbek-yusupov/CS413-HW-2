import sys, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
boxes = [
 ("Program", "setPower(60)", "#e8eef7"),
 ("1. Software", "calibration curve:\n60% power\n-> 19% duty", "#fdf1dc"),
 ("2. Electronics", "PWM driver:\nbattery on 19%,\nmotor floats the rest", "#fdf1dc"),
 ("3. Mechanics", "motor + gearbox:\ndry friction\n~0.4-0.8 V", "#fdf1dc"),
 ("Wheel", "encoder angle\n(what we\nmeasure)", "#e8eef7"),
]
fig, ax = plt.subplots(figsize=(12, 3.1), dpi=200)
ax.set_xlim(0, 12.7); ax.set_ylim(0, 3.1); ax.axis("off")
w, h, gap, y = 2.1, 1.75, 0.45, 0.75
for i, (t, s, c) in enumerate(boxes):
    x = 0.15 + i * (w + gap)
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=c, ec="#333", lw=1.2))
    ax.text(x + w/2, y + h - 0.35, t, ha="center", va="center", fontsize=12, weight="bold")
    ax.text(x + w/2, y + 0.6, s, ha="center", va="center", fontsize=9, family="monospace" if i == 0 else None)
    if i < len(boxes) - 1:
        ax.annotate("", xy=(x + w + gap - 0.04, y + h/2), xytext=(x + w + 0.04, y + h/2),
                    arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#333"))
ax.text(6.35, 0.3, "The simple model assumes the requested power reaches the motor unchanged, but layers 1 and 2 change it.",
        ha="center", fontsize=10, style="italic", color="#444")
fig.savefig(sys.argv[1], bbox_inches="tight", facecolor="white")
