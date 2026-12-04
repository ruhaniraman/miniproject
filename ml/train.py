"""
train.py - evaluate and train the action classifier, save ml/model.joblib.

  python ml/train.py                       # evaluate all variants, save the chosen one
  python ml/train.py --variant shifted     # choose another variant to save

Evaluation: leave-one-person-out as soon as data/ holds 2+ people, otherwise 5-fold
cross-validation over reps. All copies of a rep stay on the same side of the split.

Variants (what the training set contains):
  centred    only windows centred on the action
  shifted    + copies moved by up to 25 ms, because live windows move in 50 ms hops
  guarded    + windows 150-400 ms away from the action, labelled idle, so that a kick
               just entering or leaving the window is not called an action
"""
import argparse
import platform
from collections import Counter
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut, StratifiedGroupKFold

from dataset import ACTIONS, CLASSES, HALF, build, crosses_gap
from features import FEATURE_NAMES, extract
from power import SHOTS, fit_power

ML_DIR = Path(__file__).resolve().parent
FIG_DIR = ML_DIR / "figures"
MODEL_PATH = ML_DIR / "model.joblib"
SEEDS = [0, 1, 2]
TREES = 200
NEAR = [-12, -6, 6, 12]                                   # samples (2 ms each)
FAR = [-200, -150, -100, -75, 75, 100, 150, 200]         # 150 ms start: best compromise of 75-200 ms in a sweep
VARIANTS = ["centred", "shifted", "guarded"]
HOP = 25                                                  # one packet = 50 ms
STREAM = (-750, 350)                                      # -1.5 s .. +0.7 s around a rep
CONFIDENCE, REFRACTORY_S, ON_TIME_S = 0.5, 0.3, 0.35


def make_table(recs, windows):
    """One row per window or shifted copy. kind: centred / near / far."""
    by_name = {r.name: r for r in recs}
    X, rows = [], []
    for w in windows:
        r = by_name[w.recording]
        shifts = [(0, "centred")]
        if w.label in ACTIONS:
            shifts += [(s, "near") for s in NEAR] + [(s, "far") for s in FAR]
        for s, kind in shifts:
            lo, hi = w.centre + s - HALF, w.centre + s + HALF
            if lo < 0 or hi > len(r.data) or crosses_gap(r.gaps, lo, hi):
                continue
            X.append(extract(r.data[lo:hi]))
            rows.append((w.label, "idle" if kind == "far" else w.label, kind, w.person,
                         w.group))
    return np.array(X), pd.DataFrame(rows, columns=["action", "y", "kind", "person", "group"])


def new_forest(seed, n_jobs=-1):
    return RandomForestClassifier(n_estimators=TREES, class_weight="balanced",
                                  random_state=seed, n_jobs=n_jobs)


def train_mask(tab, variant):
    kinds = {"centred": ["centred"], "shifted": ["centred", "near"],
             "guarded": ["centred", "near", "far"]}[variant]
    return tab.kind.isin(kinds).to_numpy()


def splits(tab, seed):
    """Yield (name, train mask, test mask) over the whole table."""
    if tab.person.nunique() >= 2:
        for tr, te in LeaveOneGroupOut().split(tab, groups=tab.person):
            m = np.zeros(len(tab), bool)
            m[te] = True
            yield tab.person.iloc[te[0]], ~m, m
        return
    c = tab[tab.kind == "centred"]
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=seed)
    for k, (tr, te) in enumerate(cv.split(c, c.y, c.group)):
        m = tab.group.isin(set(c.group.iloc[te])).to_numpy()
        yield f"fold {k + 1}", ~m, m


def stream_rep(model, rec, centre, phase):
    """Slide over a held-out rep like live code does; return [(seconds from peak, action)]."""
    stops, X = [], []
    for stop in range(centre + STREAM[0] + phase, centre + STREAM[1], HOP):
        if stop - 2 * HALF < 0 or stop > len(rec.data) or crosses_gap(rec.gaps, stop - 2 * HALF, stop):
            continue
        stops.append(stop)
        X.append(extract(rec.data[stop - 2 * HALF:stop]))
    P = model.predict_proba(np.array(X))
    fired, quiet_until = [], -9.0
    for stop, p in zip(stops, P):
        t = (stop - HALF - centre) / 500          # window centre relative to the peak
        a = model.classes_[p.argmax()]
        if a in ACTIONS and p.max() >= CONFIDENCE and t >= quiet_until:
            fired.append((t, a))
            quiet_until = t + REFRACTORY_S
    return fired


def evaluate(X, tab, recs, windows, variant):
    use = train_mask(tab, variant)
    reps = {w.group: w for w in windows if w.label in ACTIONS}
    by_name = {r.name: r for r in recs}
    preds, stream, people = [], [], []
    lopo = tab.person.nunique() >= 2
    for seed in SEEDS:
        for name, tr, te in splits(tab, seed):
            model = new_forest(seed).fit(X[tr & use], tab.y[tr & use])
            part = tab[te].assign(pred=model.predict(X[te]), seed=seed)
            preds.append(part)
            c = part[part.kind == "centred"]
            people.append((name, (c.pred == c.y).mean()))
            model.n_jobs = 1
            for g in part.group.unique():
                if g in reps:
                    w = reps[g]
                    for phase in (0, 8, 16):
                        f = stream_rep(model, by_name[w.recording], w.centre, phase)
                        ok = [t for t, a in f if a == w.label and abs(t) <= ON_TIME_S]
                        extra = len(f) - (1 if ok else 0)
                        stream.append((w.label, g, seed, phase, bool(ok), extra,
                                       [a for t, a in f if a != w.label]))
    return (pd.concat(preds), pd.DataFrame(stream, columns=[
        "action", "group", "seed", "phase", "hit", "extra", "wrong"]), people if lopo else None)


def save_confusion(y, pred, title, path):
    cm = confusion_matrix(y, pred, labels=CLASSES)
    pct = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(6.5, 5.6))
    ax.imshow(pct, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if pct[i, j] > 0.5 else "#191919")
    ax.set_xticks(range(len(CLASSES)), CLASSES, rotation=30, ha="right")
    ax.set_yticks(range(len(CLASSES)), CLASSES)
    ax.set_xlabel("predicted")
    ax.set_ylabel("actual")
    ax.set_title(title, loc="left", fontsize=10)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return cm


def save_importance(model, path):
    """Impurity importance: how much each feature was used to split, averaged over trees."""
    imp = pd.Series(model.feature_importances_, FEATURE_NAMES).sort_values(ascending=False)[:10]
    imp.to_csv(path.with_suffix(".csv"), header=["importance"], index_label="feature")
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.barh(imp.index[::-1], imp.values[::-1], color="#2a78d6", height=0.6)
    ax.set_xlabel("importance (all features sum to 1)")
    ax.set_title("10 most important features", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return imp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=VARIANTS, default="guarded")
    args = ap.parse_args()
    FIG_DIR.mkdir(exist_ok=True)

    recs, windows = build()
    X, tab = make_table(recs, windows)
    people = sorted(tab.person.unique())
    how = ("leave-one-person-out" if len(people) >= 2 else "5-fold over reps, ONE person")
    print(f"people: {people}   evaluation: {how}, {len(SEEDS)} seeds")
    print("table:", dict(Counter(tab.kind)))

    results = {}
    for v in VARIANTS:
        pred, st, per = results[v] = evaluate(X, tab, recs, windows, v)
        c, near, far = (pred[pred.kind == k] for k in ("centred", "near", "far"))
        act = c[c.action.isin(ACTIONS)]
        wrong = far[far.pred.isin(ACTIONS) & (far.pred != far.action)]
        own = far[far.pred == far.action]
        print(f"\n[{v}] (held-out data, all seeds pooled)")
        print(f"  centred: all {np.mean(c.pred == c.y):.3f}, "
              f"actions {np.sum(act.pred == act.y)}/{len(act)}")
        print(f"  moved up to 25 ms: actions {np.sum(near.pred == near.y)}/{len(near)}")
        print(f"  off-centre 150-400 ms: wrong action {len(wrong)}/{len(far)}, "
              f"own action early/late {len(own)}/{len(far)}")
        print(f"  simulated live stream ({len(st)} runs, confidence >= {CONFIDENCE}): "
              f"detected {st.hit.sum()}, extra detections {st.extra.sum()}")
        print("    per action hit/runs: " + ", ".join(
            f"{a} {st[st.action == a].hit.sum()}/{np.sum(st.action == a)}" for a in ACTIONS))
        print("    wrong labels fired: " + str(dict(Counter(
            f"{a}->{x}" for a, l in zip(st.action, st.wrong) for x in l))))

    v = args.variant
    pred, st, per = results[v]
    c0 = pred[(pred.kind == "centred") & (pred.seed == SEEDS[0])]
    print(f"\n=== chosen: {v} | centred held-out windows, seed {SEEDS[0]}, each counted once ===")
    report = classification_report(c0.y, c0.pred, labels=CLASSES, digits=2, zero_division=0)
    cm = save_confusion(c0.y, c0.pred, f"Held-out windows, {how}", FIG_DIR / "confusion_matrix.png")
    print(report)
    print(pd.DataFrame(cm, CLASSES, CLASSES))
    if per:
        for n in people:
            print(f"  left out {n}: accuracy {np.mean([a for p, a in per if p == n]):.2f}")
    for i, a in enumerate(CLASSES):
        for j, b in enumerate(CLASSES):
            if i < j and a in ACTIONS and cm[i].sum() and cm[j].sum():
                mix = max(cm[i, j] / cm[i].sum(), cm[j, i] / cm[j].sum())
                if mix > 0.25:
                    print(f"  ! {a}/{b} confused {mix:.0%}: consider merging (gain: fewer wrong "
                          "labels; cost: the scenario can no longer tell them apart)")

    use = train_mask(tab, v)
    model = new_forest(0).fit(X[use], tab.y[use])
    model.n_jobs = 1                    # threads cost more than they save for one window
    imp = save_importance(model, FIG_DIR / "top_features.png")
    print("\ntop 10 features:\n" + imp.round(3).to_string())
    power = fit_power([w.data for w in windows if w.label in SHOTS])
    print("power calibration:", power)
    joblib.dump({"model": model, "features": FEATURE_NAMES, "power": power, "variant": v,
                 "people": people, "evaluation": how,
                 "versions": {"python": platform.python_version(), "numpy": np.__version__,
                              "sklearn": sklearn.__version__}}, MODEL_PATH, compress=3)
    (FIG_DIR / "evaluation.txt").write_text(f"{how}, variant {v}, people {people}\n\n{report}\n"
                                            f"{pd.DataFrame(cm, CLASSES, CLASSES)}\n")
    print(f"\nsaved {MODEL_PATH} ({MODEL_PATH.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
