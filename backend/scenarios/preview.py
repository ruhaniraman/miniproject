"""Save a top-down GIF of a scenario: python -m backend.scenarios.preview messi_gvardiol"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import Rectangle

HERE = Path(__file__).parent


def draw(ax, scenario, i):
    f = scenario["frames"][i]
    ax.clear()
    ax.set(xlim=(-2, 122), ylim=(82, -2), aspect="equal")  # StatsBomb y grows downwards
    ax.axis("off")
    for x, y, w, h in ((0, 0, 120, 80), (0, 18, 18, 44), (102, 18, 18, 44), (120, 36, 1.5, 8), (60, 0, 0, 80)):
        ax.add_patch(Rectangle((x, y), w, h, fill=False, color="gray"))
    for p in f["players"]:
        color = "gold" if p["is_target"] else "tab:blue" if p["team"] == "attack" else "tab:red"
        ax.scatter(p["x"], p["y"], s=110, color=color, edgecolors="black")
        ax.annotate(p["id"], (p["x"], p["y"]), ha="center", va="center", fontsize=5)
    ax.scatter(*f["ball"], s=25, color="black", zorder=5)
    now = [a["action"] for a in scenario["pro_actions"] if 0 <= f["t"] - a["t"] < 0.8]
    ax.set_title(f'{scenario["title"]}   {f["t"]:.1f} s   {" ".join(now).upper()}')


def main():
    for name in sys.argv[1:] or sorted(p.stem for p in (HERE / "data").glob("*.json")):
        scenario = json.loads((HERE / "data" / f"{name}.json").read_text(encoding="utf-8"))
        fig, ax = plt.subplots(figsize=(8, 5.6))
        animation = FuncAnimation(fig, lambda i: draw(ax, scenario, i), frames=len(scenario["frames"]))
        out = HERE / "previews" / f"{name}.gif"
        out.parent.mkdir(exist_ok=True)
        animation.save(out, writer=PillowWriter(fps=10))
        plt.close(fig)
        print(f"Saved {out}")


if __name__ == "__main__":
    main()
