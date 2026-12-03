"""
plot_windows.py - pictures for checking by eye that the windows are aligned.

  python ml/plot_windows.py       # writes ml/figures/*.png

windows_<class>.png   every window of a class overlaid, one panel per gyro axis
wide_<action>_<rec>.png   one panel per rep, +/-1.2 s around the chosen peak, with
                          the biggest forward swing (gz maximum) marked for comparison
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from dataset import ACTIONS, CLASSES, FS_HZ, HALF, build

FIG_DIR = Path(__file__).resolve().parent / "figures"
COLORS = {"gx": "#2a78d6", "gy": "#eb6834", "gz": "#4a3aa7"}   # colour-blind checked
INK, MUTED, SURFACE = "#0b0b0b", "#898781", "#fcfcfb"
WIDE_S = 1.2
SMOOTH = np.ones(11) / 11

plt.rcParams.update({"figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                     "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})


def plot_class(label, windows):
    ws = np.array([w.data for w in windows])
    ms = (np.arange(2 * HALF) - HALF) * 1000 / FS_HZ
    fig, axs = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
    for ax, name, col in zip(axs, ("gx", "gy", "gz"), (3, 4, 5)):
        ax.plot(ms, ws[:, :, col].T, color=COLORS[name], lw=0.8,
                alpha=0.55 if len(ws) < 60 else 0.12)
        ax.plot(ms, np.median(ws[:, :, col], axis=0), color=INK, lw=2)
        ax.axvline(0, color=MUTED, lw=0.8, ls="--")
        ax.axhline(0, color=MUTED, lw=0.5)
        ax.set_ylabel(f"{name} (deg/s)")
    axs[0].set_title(f"{label}: {len(ws)} windows (black = median, dashed = window centre)",
                     loc="left")
    axs[-1].set_xlabel("ms from window centre")
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"windows_{label}.png", dpi=110)
    plt.close(fig)


def plot_wide(label, rec):
    taps = [t for t in rec.taps if t["label"] == label]
    if not taps:
        return
    rows = (len(taps) + 1) // 2
    fig, axs = plt.subplots(rows, 2, figsize=(14, 2.3 * rows), sharex=True, squeeze=False)
    n = int(WIDE_S * FS_HZ)
    for ax, tap in zip(axs.ravel(), taps):
        p = tap["peak"]
        lo, hi = max(0, p - n), min(len(rec.t), p + n)
        ms = (rec.t[lo:hi] - rec.t[p]) * 1000
        for name, col in (("gx", 3), ("gy", 4), ("gz", 5)):
            ax.plot(ms, rec.data[lo:hi, col], color=COLORS[name], lw=1.2, label=name)
        gz = np.convolve(rec.data[lo:hi, 5], SMOOTH, mode="same")
        q = int(np.argmax(gz))
        ax.axvspan(-200, 200, color=MUTED, alpha=0.15, lw=0, label="400 ms window")
        ax.axvline(ms[q], color=COLORS["gz"], lw=1, ls=":", label="gz maximum")
        ax.set_title(f"id {tap['event_id']}: tap {tap['lag']:.2f} s late, "
                     f"gz max at {ms[q]:+.0f} ms", loc="left", fontsize=9)
    for ax in axs.ravel()[len(taps):]:
        ax.set_visible(False)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.suptitle(f"{label}, {rec.name}: deg/s vs ms from chosen peak", x=0.01, ha="left", y=0.995)
    fig.legend(h, l, loc="upper right", ncol=5, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(FIG_DIR / f"wide_{label}_{rec.name}.png", dpi=80)
    plt.close(fig)


def main():
    FIG_DIR.mkdir(exist_ok=True)
    recs, windows = build()
    for c in CLASSES:
        ws = [w for w in windows if w.label == c]
        if ws:
            plot_class(c, ws)
    for r in recs:
        for a in ACTIONS:
            plot_wide(a, r)
    print(f"saved to {FIG_DIR}")


if __name__ == "__main__":
    main()
