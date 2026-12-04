# P2 (ML) progress and to-do

Branch `p2-ml`. Everything is committed locally; nothing has been pushed.

## Done

- [x] Step 1: `dataset.py`, `plot_windows.py` (kicks centred on gz peak, turns on gyro magnitude)
- [x] Step 2: `features.py` (81 features, about 0.17 ms)
- [x] Step 3: `train.py`, `model.joblib`, confusion matrix and top features in `figures/`
- [x] Step 4: `power.py` (667 deg/s = 10, 1361 deg/s = 95)
- [x] Step 5: `action_model.py` (about 1.1 ms; one 12.4 ms spike in 3000 calls)
- [x] Step 6: `live_test.py`, `live_config.json` (tested by UDP replay only)
- [x] Step 7: `recording_protocol.md`

Pilot results (ONE person): 37/40 actions on held-out reps; 112/120 in a held-out stream
(touch 27/30, turn 30/30, ground_shot 25/30, volley 30/30), 4 extra detections (repeated turns).

## To do: before recording

- [x] Look at `figures/windows_*.png`, `figures/confusion_matrix.png`, `figures/top_features.png`
- [x] Run `python ml/live_test.py` with the **real sensor**, a few of each action
- [x] Review `recording_protocol.md`: touch style wording, both turn directions, harder running
- [x] Agree Messi's turn directions with P4: first turn right (clockwise), second **left** (anticlockwise), seen from above
- [x] Commit the `.gitignore` edit (`data/`): it is yours and still uncommitted. Change it to `/data/` first, or it also hides `backend/scenarios/data/`

## Real-sensor test, 4 December 2026 (Manosh + 2 others)

Reported by Manosh; no recordings or per-action counts were saved, except one partial run.

| Action | Result | Cause |
|---|---|---|
| touch | fine | confidence was only 0.55-0.60 in the partial run |
| turn left | not detected | all 10 training turns go one way; sign-flipping their yaw gives 0/10 `turn` (10/10 `idle`) |
| ground_shot | fine for Manosh, power very low for the other two | power scale is fitted on Manosh's 20 shots only |
| volley | rarely or never detected | not confirmed: likely too little variety (see below) |

Offline check: the 10 pilot volleys (training data) with motion scaled down. Crude, but shows the trend:

| Motion strength | detected as volley (>= 0.5) | classified ground_shot | mean power |
|---|---|---|---|
| 100% | 10/10 | 0/10 | 73 |
| 90% | 6/10 | 3/10 | 59 |
| 80% | 3/10 | 7/10 | 45 |
| 70% | 0/10 | 9/10 | 30 |

So a weaker volley is called ground_shot: the model uses speed. Lowering the volley threshold can't
fix that; varied volleys can. A power toggle changes the score only, not detection.

## To do: from the real-sensor test

- [ ] Volley: save a recording of failing volleys and check whether they come out as ground_shot or idle (with half credit, ground_shot still costs half the marks)
- [x] Volley: record more from everyone, soft / normal / hard, each from standing and after a short walk-in
- [x] Ground shot: record hard ones too, so speed alone can't separate them from volleys
- [x] Turn: record 20 left and 20 right per person
- [x] Retrain, then check leave-one-person-out volley and turn recall; if volley is still poor, try strength-independent features
- [x] Power: after retraining, check each person's power range (the scale refits on everyone's shots)
- [x] Power: if still unfair, choose a boys/girls toggle or a per-player calibration (3 hard kicks; suggested, since strength varies within each group)
- [x] Power: **team decision first.** Either option needs a player setting: not in `predict(window, foot)` or `POST /session/start` (shared contract); P3 and frontend affected
- [ ] P4: their full-power targets (volley 80, ground_shot 50) assume Manosh's scale; agree any change together
- [ ] Turn: one turn was counted twice, 350 ms apart; try `refractory_ms` 500 (Messi's turns are 1.4 s apart, so that's safe)
- [ ] Real-sensor test of the full Messi sequence: does the quarter turn before the cut-back show up as an extra `turn`?
- [ ] Strap the power supply and tape the plug (USB came out on a ground shot)

## Agreed with P4

`messi_gvardiol` pro actions (turn times from real-time video, about ±0.2 s; directions are notes only, not in the JSON):

| Scenario time | Action | Direction |
|---|---|---|
| 1.5 s | touch | - |
| 8.7 s | turn | right (clockwise) |
| 10.1 s | turn | **left** (anticlockwise) |
| 12.89 s | ground_shot (cut-back) | - |

`mbappe_volley`: one volley at 6.43 s, checked by P4.

Scoring: a shot at the right moment with the wrong shot type (volley vs ground_shot) gets **half** marks, not zero.

What this means for P2:
- The left turn is in the Messi moment itself, so it can't be avoided: recording left turns is top priority
- Half credit softens volley-called-ground_shot, but volleys must still be recognised for full marks
- Messi also makes a quarter turn left near the cut-back (about 11.6 s into P4's clip), bursting along the goal line. If players copy it and the model calls it a turn, they lose points for an extra action
- `ml/pro_actions.py` must return the same four actions and times as P4's scenario JSON (read them from it rather than copying, so they can't drift)

## Done: `recording_protocol.md` updated (16 sets of 10, `3` = ignore key around the run)

- [x] Idle/run: press `3` in LABEL mode just before the player starts running, then `2` once running, so the first strides aren't saved as idle
- [x] Moving reps: 10 of each 40 as "walk 2-3 steps in, then stop" (no jogging: a stride could beat a soft touch's peak)
- [x] Taps: press as the foot lands (pilot taps were up to 2.25 s late; the search limit is 2.5 s)
- [x] Volley: more variety, soft / normal / hard, standing and walk-in, from everyone
- [x] Decided: no ball (air kicks). Was: real ball on the day? If yes, record about half of the touches and shots with a ball
- [x] Decided: full 40 reps. Was: if time is short, 20 reps per action instead of 40, but keep all 3 people
- [x] P4: Messi's turn times timed from video (P4 committed locally, not pushed yet)

## To do: recording (all 4 of us, Manosh again too)

- [x] Mounting check per person (stand still 10 s, ay about +1)
- [x] Idle and run first; press `3` after running, before `m` (protocol section 3)
- [x] About 40 taps each of touch, turn, ground_shot, volley, including hard ground shots and soft volleys
- [x] After each person: `check_recording.py`, `python ml/dataset.py`, `python ml/plot_windows.py`
- [ ] Share `data/` on Google Drive (never commit it)

## To do: after recording

- [x] `python ml/train.py`: leave-one-person-out starts automatically. Only the split was tested (with a made-up second person)
- [ ] Recheck the guard distance (150 ms) and 0.5 thresholds: both were chosen on the pilot data
- [ ] Check ground_shot vs volley with hard ground shots and soft volleys
- [ ] Check ground_shot recall and low confidences (many are only 0.5-0.6)
- [ ] Check the repeated turn detections (raise `refractory_ms` or the turn threshold if needed)
- [x] `python ml/power.py` and `python ml/action_model.py` (power scale, speed)
- [ ] Real-sensor test again; tune `live_config.json`
- [ ] Save and commit the new `model.joblib` and figures; tell P3 the model changed

## Power levels (done, 4 December 2026)

Beginner / intermediate (default) / advanced instead of boys/girls: power 10 at 500 deg/s, power 95 at
900 / 1100 / 1300 deg/s. `predict(window, "R", level=...)`, `live_test.py --level`, 8 tests in
`ml/test_power_levels.py`. Written into CLAUDE.md (interfaces 2 and 5 + "Power levels").

## To do: tell teammates

- [ ] P3: `POST /session/start` takes optional `"level"` (default intermediate); pass it to
      `model.predict(window, foot, level=level)`; add `level` to the stub model's `predict` and to leaderboard entries
- [ ] Frontend: level picker on the start screen; show level on the leaderboard

- [ ] P3: install `scikit-learn==1.9.1`; another version stops the model loading on purpose
- [ ] P3: loading on Python 3.11 is untested (trained on 3.13.5); please try it
- [ ] P3: `predict` answers for every window, so apply the 0.5 threshold and 300 ms pause (copy `Detector` in `live_test.py`)
- [ ] P3: detections arrive about 115 ms after the peak (14-282 ms); account for it in the attempt time `t`
- [ ] P4: ground shots usually have low power (typical about 20), so set power targets per action

## Trained on 4 people, 4 December 2026

Data: manosh (new + pilot), eesha, elsa, ruhani; 2446 windows. 15 double taps / no-kick taps removed
(originals in `data/discarded/*_events_original.csv`). Turn windows now centre on the twist (|gy|, 50 ms
smoothing) instead of gyro magnitude: windows missing the twist went from 17 to 5 (13 were eesha's).

Leave-one-person-out, chosen variant `guarded`, centred held-out windows: accuracy 0.84
(eesha 0.84, elsa 0.89, manosh 0.78, ruhani 0.91). Recall: touch 0.72, turn 0.88, ground_shot 0.69,
volley 0.76, idle 1.00, run 0.68 (run -> idle). Main confusion still volley <-> ground_shot (34 + 24).
Simulated live stream: turn 87%, volley 67%, touch 61%, ground_shot 55% hit.
Power scale refit on 326 shots: 545 deg/s = 10, 1282 deg/s = 95. Median volley power:
manosh 70, ruhani 48, eesha 31, elsa 28. predict: median 1.14 ms, max 3.3 ms.

Next: real-sensor test with `live_test.py`; the power fairness decision (P4's volley target 80 is above
elsa's best, 57).

## To do: hackathon / hand-over

- [ ] `ml/pro_actions.py`: action lists for both moments (P2 checklist in CLAUDE.md)
- [ ] Full run with P3's backend for both moments (close `live_test.py`: one program per UDP port 5005)
- [ ] Push / merge `p2-ml` when the team is ready
