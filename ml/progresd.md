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

- [ ] Look at `figures/windows_*.png`, `figures/confusion_matrix.png`, `figures/top_features.png`
- [ ] Run `python ml/live_test.py` with the **real sensor**, a few of each action
- [ ] Review `recording_protocol.md`: touch style wording, both turn directions, harder running
- [ ] Agree Messi's turn directions with P4
- [ ] Commit the `.gitignore` edit (`data/`): it is yours and still uncommitted

## To do: recording (3 new people)

- [ ] Mounting check per person (stand still 10 s, ay about +1)
- [ ] Idle and run first; **press `1` before `m`** or that person's run data is dropped
- [ ] About 40 taps each of touch, turn, ground_shot, volley, including hard ground shots and soft volleys
- [ ] After each person: `check_recording.py`, `python ml/dataset.py`, `python ml/plot_windows.py`
- [ ] Share `data/` on Google Drive (never commit it)

## To do: after recording

- [ ] `python ml/train.py`: leave-one-person-out starts automatically. Only the split was tested (with a made-up second person)
- [ ] Recheck the guard distance (150 ms) and 0.5 thresholds: both were chosen on the pilot data
- [ ] Check ground_shot vs volley with hard ground shots and soft volleys
- [ ] Check ground_shot recall and low confidences (many are only 0.5-0.6)
- [ ] Check the repeated turn detections (raise `refractory_ms` or the turn threshold if needed)
- [ ] `python ml/power.py` and `python ml/action_model.py` (power scale, speed)
- [ ] Real-sensor test again; tune `live_config.json`
- [ ] Save and commit the new `model.joblib` and figures; tell P3 the model changed

## To do: tell teammates

- [ ] P3: install `scikit-learn==1.9.1`; another version stops the model loading on purpose
- [ ] P3: loading on Python 3.11 is untested (trained on 3.13.5); please try it
- [ ] P3: `predict` answers for every window, so apply the 0.5 threshold and 300 ms pause (copy `Detector` in `live_test.py`)
- [ ] P3: detections arrive about 115 ms after the peak (14-282 ms); account for it in the attempt time `t`
- [ ] P4: ground shots usually have low power (typical about 20), so set power targets per action

## To do: hackathon / hand-over

- [ ] `ml/pro_actions.py`: action lists for both moments (P2 checklist in CLAUDE.md)
- [ ] Full run with P3's backend for both moments (close `live_test.py`: one program per UDP port 5005)
- [ ] Push / merge `p2-ml` when the team is ready
