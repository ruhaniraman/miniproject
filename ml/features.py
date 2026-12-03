"""
features.py - turn one 400 ms window (200, 6) into a fixed list of numbers.

  python ml/features.py           # report: which features separate which classes

extract() is used for training AND live prediction, so the two can never differ.
"""
import numpy as np

FS_HZ = 500
DT = 1.0 / FS_HZ
AXES = ["ax", "ay", "az", "gx", "gy", "gz"]
SMOOTH = np.ones(11) / 11         # 22 ms, only used to find swing phases
GRAVITY_N = 25                    # first 50 ms
IU = np.triu_indices(6, k=1)

FEATURE_NAMES = (
    [f"{a}_{s}" for s in ("mean", "std", "min", "max", "range", "energy") for a in AXES]
    + [f"{m}_{s}" for m in ("accmag", "gyromag") for s in ("peak", "mean", "t_peak")]
    + ["jerk_acc_peak", "jerk_gyro_peak"]
    + [f"{a}_zero_cross" for a in AXES]
    + [f"corr_{AXES[i]}_{AXES[j]}" for i, j in zip(*IU)]
    + ["grav_x", "grav_y", "grav_z"]
    + ["swing_back", "swing_forward", "swing_follow", "swing_total",      # degrees, gz
       "swing_gx_back", "swing_gx_forward", "swing_gx_follow", "swing_gx_total",
       "swing_gx_all", "swing_gy_total", "swing_ms", "gx_window", "gy_window"]
)


def swing_phases(gz):
    """(b, f, p, e): backswing is b..f, forward swing f..p, follow-through p..e.
    Anchored on the gz maximum; each swing is found from zero, so nothing accumulates."""
    g = np.convolve(gz, SMOOTH, mode="same")
    p = int(np.argmax(g))
    if g[p] <= 0:
        return p, p, p, p
    neg = np.flatnonzero(g[:p] <= 0)
    f = int(neg[-1]) + 1 if len(neg) else 0
    neg = np.flatnonzero(g[p:] <= 0)
    e = p + int(neg[0]) if len(neg) else len(g)
    pos = np.flatnonzero(g[:f] > 0)
    b = int(pos[-1]) + 1 if len(pos) else 0
    return b, f, p, e


def swing_features(w):
    gx, gy, gz = w[:, 3], w[:, 4], w[:, 5]
    b, f, p, e = swing_phases(gz)
    deg = lambda x, i, j: float(x[i:j].sum() * DT)
    return [deg(gz, b, f), deg(gz, f, p), deg(gz, p, e), deg(gz, f, e),
            deg(gx, b, f), deg(gx, f, p), deg(gx, p, e), deg(gx, f, e),
            deg(gx, b, e), deg(gy, f, e), (e - f) * DT * 1000,
            deg(gx, 0, len(gx)), deg(gy, 0, len(gy))]


def extract(window):
    """(200, 6) window -> 1-D float array in FEATURE_NAMES order."""
    w = np.asarray(window, dtype=float)
    mean, std, lo, hi = w.mean(0), w.std(0), w.min(0), w.max(0)
    c = w - mean
    acc = np.sqrt((w[:, :3] ** 2).sum(1))
    gyr = np.sqrt((w[:, 3:] ** 2).sum(1))
    d = np.diff(w, axis=0) / DT
    cov = c.T @ c / len(w)
    denom = np.outer(std, std)
    corr = np.divide(cov, denom, out=np.zeros_like(cov), where=denom > 1e-12)
    # crossings of the window's own mean: gravity keeps some accel axes off zero
    zc = (np.diff(np.signbit(c).astype(np.int8), axis=0) != 0).sum(0)
    return np.concatenate([
        mean, std, lo, hi, hi - lo, (w ** 2).mean(0),
        [acc.max(), acc.mean(), acc.argmax() * DT * 1000,
         gyr.max(), gyr.mean(), gyr.argmax() * DT * 1000],
        [np.sqrt((d[:, :3] ** 2).sum(1)).max(), np.sqrt((d[:, 3:] ** 2).sum(1)).max()],
        zc, corr[IU], w[:GRAVITY_N, :3].mean(0), swing_features(w),
    ])


def main():
    import time
    from itertools import combinations
    from sklearn.metrics import roc_auc_score
    from dataset import CLASSES, build

    recs, windows = build()
    X = np.array([extract(w.data) for w in windows])
    y = np.array([w.label for w in windows])
    assert X.shape[1] == len(FEATURE_NAMES) and np.isfinite(X).all()
    t = time.perf_counter()
    for w in windows:
        extract(w.data)
    print(f"{X.shape[1]} features, {(time.perf_counter() - t) / len(windows) * 1000:.2f} ms each\n")

    show = ["swing_back", "swing_forward", "swing_follow", "swing_total", "swing_gx_back",
            "swing_gx_forward", "swing_gx_follow", "swing_gx_total", "swing_gx_all",
            "gx_window", "gy_window", "gz_max", "gy_min", "gyromag_peak", "accmag_peak"]
    print("median [min, max] per class")
    print(f"{'':18s}" + "".join(f"{c:>22s}" for c in CLASSES))
    for n in show:
        v = X[:, FEATURE_NAMES.index(n)]
        print(f"{n:18s}" + "".join(
            f"{f'{np.median(v[y == c]):.0f} [{v[y == c].min():.0f}, {v[y == c].max():.0f}]':>22s}"
            for c in CLASSES))

    print("\nBest single features per pair (AUC: 1.00 = perfectly separated, 0.50 = useless)")
    for a, b in combinations(CLASSES, 2):
        m = (y == a) | (y == b)
        auc = np.array([roc_auc_score(y[m] == b, X[m, j]) for j in range(X.shape[1])])
        auc = np.maximum(auc, 1 - auc)
        top = np.argsort(-auc, kind="stable")[:4]
        print(f"  {a:>11s} vs {b:12s} {np.sum(auc > 0.999):3d} perfect; "
              + ", ".join(f"{FEATURE_NAMES[j]} {auc[j]:.2f}" for j in top))

    print("\nground_shot vs volley, swing features:")
    m = (y == "ground_shot") | (y == "volley")
    for n in FEATURE_NAMES[FEATURE_NAMES.index("swing_back"):]:
        auc = roc_auc_score(y[m] == "volley", X[m, FEATURE_NAMES.index(n)])
        print(f"  {n:18s} AUC {max(auc, 1 - auc):.2f}")

    # is the angle just strength in disguise? compare within shots only

    for c in ("ground_shot", "volley"):
        k = y == c
        r = np.corrcoef(X[k, FEATURE_NAMES.index("gyromag_peak")],
                        X[k, FEATURE_NAMES.index("swing_total")])[0, 1]
        print(f"  {c}: correlation of swing angle with gyro peak = {r:+.2f}")
    print("\nswing_total / gx_total / gx_all / gyro peak per shot:")
    for w, x in zip(windows, X):
        if w.label in ("ground_shot", "volley"):
            g = lambda n: x[FEATURE_NAMES.index(n)]
            print(f"  {w.label:12s} id {w.event_id:3d}  {g('swing_total'):6.0f} "
                  f"{g('swing_gx_total'):6.0f} {g('swing_gx_all'):6.0f} {g('gyromag_peak'):6.0f}")


if __name__ == "__main__":
    main()
