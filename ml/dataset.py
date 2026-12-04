"""
dataset.py - turn the raw recordings in data/ into labelled 400 ms windows.

  python ml/dataset.py            # print what was loaded, skipped and flagged

Every <name>_samples.csv directly inside data/ is loaded with its _events.csv.
Subfolders (data/discarded/) are ignored. Nothing in data/ is ever modified.
"""
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

FS_HZ = 500
WINDOW = 200                      # samples = 400 ms (fixed by the shared contract)
HALF = WINDOW // 2
AXES = ["ax", "ay", "az", "gx", "gy", "gz"]
ACTIONS = ["touch", "turn", "ground_shot", "volley"]
LABEL_CLASSES = ["idle", "run"]
CLASSES = LABEL_CLASSES + ACTIONS
U32 = 2 ** 32                     # ESP32 micros() wraps here

SEARCH_BEFORE_S = 2.5             # taps are late, so look mostly backwards
SEARCH_AFTER_S = 0.3
SMOOTH = 11                       # samples (22 ms): one noisy sample can't become the "peak"
TURN_SMOOTH = 25                  # samples (50 ms), turns only: see peak_signal
GAP_US = 4000                     # normal step is 2000 us; more than this = missing samples
DOUBLE_TAP_S = 0.5
MIN_PEAK_DIST_S = 1.0             # idle/run windows stay this far from any action peak
LAG_OK_S = (0.2, 2.0)             # taps outside this lateness are flagged, not dropped
BLOCK_S = 10.0                    # idle/run windows are grouped in blocks for cross-validation


@dataclass
class Recording:
    name: str
    person: str
    t: np.ndarray                 # seconds since the first sample (wrap-safe)
    data: np.ndarray              # (n, 6) in AXES order
    labels: np.ndarray            # LABEL-mode label per sample
    gaps: np.ndarray              # index i where samples i and i+1 are not consecutive
    taps: list = field(default_factory=list)      # dicts: label, event_id, t_tap, peak
    notes: list = field(default_factory=list)     # things a human should look at


@dataclass
class Window:
    data: np.ndarray              # (200, 6)
    label: str
    person: str
    recording: str
    group: str                    # windows sharing a group must never be split train/test
    centre: int                   # sample index in the recording
    event_id: int | None = None


def unwrap_seconds(t_us):
    """ESP32 micros() -> seconds from the first sample, surviving the 71.6 min wrap."""
    t_us = np.asarray(t_us, dtype=np.int64)
    steps = np.diff(t_us) % U32
    return np.concatenate([[0], np.cumsum(steps)]) / 1e6


def tap_seconds(tap_us, first_us):
    """Tap time relative to the first sample. Valid for recordings under 71.6 min."""
    return ((int(tap_us) - int(first_us)) % U32) / 1e6


def person_name(raw):
    """'manosh_pilot' and 'manosh' are one person; counting them twice would leak
    the test person into training in leave-one-person-out."""
    return str(raw).strip().lower().removesuffix("_pilot")


def smooth(x):
    return np.convolve(x, np.ones(SMOOTH) / SMOOTH, mode="same")


def peak_signal(data, label):
    """The signal whose maximum marks the action. Kicks: forward leg swing (gz), because
    gyro magnitude picked the backswing or a body turn in 5 of 10 pilot touches.
    Turns: twist speed about the shin, |gy| (so either direction works). Gyro magnitude
    picked the step into the turn instead of the twist in 13 of 39 of one person's turns.
    Smoothed over 50 ms so a short foot-landing spike on gy can't win over the twist."""
    if label == "turn":
        return np.convolve(np.abs(data[:, 4]), np.ones(TURN_SMOOTH) / TURN_SMOOTH, mode="same")
    return smooth(data[:, 5])


def crosses_gap(gaps, lo, hi):
    """True if samples lo..hi-1 are not all consecutive."""
    return bool(np.any((gaps >= lo) & (gaps < hi - 1)))


def load_recording(samples_path):
    samples_path = Path(samples_path)
    name = samples_path.name.removesuffix("_samples.csv")
    events_path = samples_path.with_name(f"{name}_events.csv")
    if not events_path.exists():
        raise FileNotFoundError(f"{samples_path.name} has no matching {events_path.name}")

    s = pd.read_csv(samples_path)
    s = s[s.foot == "R"].reset_index(drop=True)
    if len(s) < WINDOW:
        raise ValueError(f"{samples_path.name}: no usable right-foot samples")
    # an ESP32 reboot restarts micros(), which looks like a huge jump forwards
    step = np.diff(s.t_us.to_numpy(np.int64)) % U32
    if np.any(step > 60e6):
        raise ValueError(f"{samples_path.name}: clock jump over 60 s (sensor reboot?). "
                         "Re-record or split the file.")

    rec = Recording(name=name, person=person_name(s.person.iloc[0]),
                    t=unwrap_seconds(s.t_us), data=s[AXES].to_numpy(float),
                    labels=s.label.fillna("").to_numpy(str),
                    gaps=np.where(step > GAP_US)[0])
    if np.isnan(rec.data).any():
        raise ValueError(f"{samples_path.name}: empty sensor values")
    for g in rec.gaps:
        rec.notes.append(f"gap of {step[g] / 1000:.0f} ms at {rec.t[g]:.2f} s")

    e = pd.read_csv(events_path)
    last = {}                                      # label -> time of its last kept tap
    for row in e.itertuples():
        if pd.isna(row.R_t_us_est):
            rec.notes.append(f"tap {row.event_id}: no sensor time, skipped")
            continue
        if row.label not in ACTIONS:
            rec.notes.append(f"tap {row.event_id}: '{row.label}' is not an action, skipped")
            continue
        t = tap_seconds(row.R_t_us_est, s.t_us.iloc[0])
        if row.label in last and abs(t - last[row.label]) < DOUBLE_TAP_S:
            rec.notes.append(f"tap {row.event_id}: double tap, dropped")
            continue
        last[row.label] = t
        rec.taps.append({"label": row.label, "event_id": int(row.event_id), "t_tap": t})
    refine_taps(rec)
    return rec


def refine_taps(rec):
    """Move every tap to the true peak of its action (see peak_signal)."""
    signals = {a: peak_signal(rec.data, a) for a in ACTIONS}
    kept, prev = [], None
    for tap in rec.taps:
        lo, hi = np.searchsorted(rec.t, [tap["t_tap"] - SEARCH_BEFORE_S,
                                         tap["t_tap"] + SEARCH_AFTER_S])
        who = f"tap {tap['event_id']} ({tap['label']})"
        if hi - lo < WINDOW:
            rec.notes.append(f"{who}: outside the recording, skipped")
            continue
        sig = signals[tap["label"]]
        p = int(lo + np.argmax(sig[lo:hi]))
        tap.update(peak=p, t_peak=rec.t[p], lag=tap["t_tap"] - rec.t[p], mag=sig[p])
        if not LAG_OK_S[0] <= tap["lag"] <= LAG_OK_S[1]:
            rec.notes.append(f"{who}: unusual lateness {tap['lag']:.2f} s, check the plot")
        if p - lo < SMOOTH or hi - p <= SMOOTH:
            rec.notes.append(f"{who}: peak sits on the edge of the search window, check")
        if prev is not None and tap["t_peak"] - prev["t_peak"] < 1.0:
            rec.notes.append(f"{who}: peak under 1 s from tap {prev['event_id']}, check")
        kept.append(tap)
        prev = tap
    rec.taps = kept


def load_all(data_dir=DATA_DIR):
    data_dir = Path(data_dir)
    paths = sorted(data_dir.glob("*_samples.csv"))          # top level only
    if not paths:
        raise FileNotFoundError(f"no *_samples.csv in {data_dir}")
    for ev in data_dir.glob("*_events.csv"):
        if not ev.with_name(ev.name.replace("_events.csv", "_samples.csv")).exists():
            raise FileNotFoundError(f"{ev.name} has no matching samples file")
    return [load_recording(p) for p in paths]


def label_stretches(rec):
    """(label, start, stop) for each run of one LABEL-mode label."""
    cuts = np.where(rec.labels[1:] != rec.labels[:-1])[0] + 1
    edges = np.concatenate([[0], cuts, [len(rec.labels)]])
    return [(rec.labels[a], int(a), int(b)) for a, b in zip(edges[:-1], edges[1:])]


def cut_windows(rec):
    out = []
    for tap in rec.taps:
        lo, hi = tap["peak"] - HALF, tap["peak"] + HALF
        if lo < 0 or hi > len(rec.data) or crosses_gap(rec.gaps, lo, hi):
            rec.notes.append(f"tap {tap['event_id']} ({tap['label']}): window crosses a gap "
                             "or the file edge, skipped")
            continue
        out.append(Window(rec.data[lo:hi].copy(), tap["label"], rec.person, rec.name,
                          f"{rec.name}/rep{tap['event_id']}", tap["peak"], tap["event_id"]))

    peaks = np.array([tap["t_peak"] for tap in rec.taps])
    tap_times = np.array([tap["t_tap"] for tap in rec.taps])
    for label, a, b in label_stretches(rec):
        if label not in LABEL_CLASSES:
            continue
        t0, t1 = rec.t[a], rec.t[b - 1]
        # TAP mode keeps the last label on every row, so a stretch with taps inside is
        # really "unlabelled movement", not clean idle/run.
        n_taps = int(np.sum((tap_times >= t0) & (tap_times <= t1)))
        if n_taps:
            rec.notes.append(f"'{label}' stretch {t0:.0f}-{t1:.0f} s contains {n_taps} taps, "
                             "not used as idle/run")
            continue
        for lo in range(a, b - WINDOW + 1, WINDOW):
            hi = lo + WINDOW
            if crosses_gap(rec.gaps, lo, hi):
                continue
            if len(peaks) and np.any((peaks > rec.t[lo] - MIN_PEAK_DIST_S)
                                     & (peaks < rec.t[hi - 1] + MIN_PEAK_DIST_S)):
                continue
            block = int((rec.t[lo] - t0) // BLOCK_S)
            out.append(Window(rec.data[lo:hi].copy(), label, rec.person, rec.name,
                              f"{rec.name}/{label}@{t0:.0f}/block{block}", lo + HALF))
    have = {w.label for w in out}
    for label in CLASSES:
        if label not in have:
            rec.notes.append(f"WARNING: no '{label}' windows in this recording")
    return out


def build(data_dir=DATA_DIR):
    """-> (recordings, windows). The one call every other script uses."""
    recs = load_all(data_dir)
    windows = [w for r in recs for w in cut_windows(r)]
    return recs, windows


def main():
    recs, windows = build()
    for r in recs:
        mine = [w for w in windows if w.recording == r.name]
        print(f"\n{r.name}  person={r.person}  {len(r.t)} samples, {r.t[-1]:.0f} s")
        print("  windows: " + ", ".join(f"{c} {sum(w.label == c for w in mine)}" for c in CLASSES))
        for a in ACTIONS:
            lag = [x["lag"] for x in r.taps if x["label"] == a]
            mag = [x["mag"] for x in r.taps if x["label"] == a]
            if lag:
                print(f"  {a:12s} lateness {min(lag):.2f}-{max(lag):.2f} s   "
                      f"peak {min(mag):.0f}-{max(mag):.0f} deg/s")
        for n in r.notes:
            print("  ! " + n)
    print(f"\nTOTAL {len(windows)} windows from {len({w.person for w in windows})} person(s)")


if __name__ == "__main__":
    main()
