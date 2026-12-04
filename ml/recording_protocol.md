# Recording protocol (3 new people)

Per person: **40 touch, 40 turn, 40 ground_shot, 40 volley**, plus idle and run. About 25-30 minutes.
Two people: the **player** moves, the **operator** presses keys. No ball (air kicks only).

## 1. Mount the sensor and check it

1. Outer side of the **right** lower leg, 2-3 finger widths above the ankle bone. Component side facing **out**, Y arrow pointing **up** the leg. Strap it tight: it must not slide or wobble.
2. Power it on and keep the leg **still** for about 2 s while the LED is solid (gyro calibration).
3. From the project folder, start a short check recording (close `live_test.py` and the backend first: one program per port):

       python sensors/tools/recorder.py --person check --outdir data/discarded --mode label

   Stand still for **10 s**, then press `q`.
4. Print the averages (use the file name the recorder showed):

       python -c "import pandas as pd,sys; print(pd.read_csv(sys.argv[1])[['ax','ay','az','gx','gy','gz']].mean().round(2))" data/discarded/check_<datetime>_samples.csv

   - **ay should be about +1** (0.9 to 1.05), ax and az small (within about 0.3), gx/gy/gz near 0 (within about 2).
   - ay near -1: upside down. ax or az near 1: rotated. Fix it and repeat. Do not record with a wrong mount.

Repeat this for **every person**, and again if the strap is moved.

## 2. Idle and run first (LABEL mode)

Start the real recording while the player already stands still (every row starts as "idle"):

    python sensors/tools/recorder.py --person NAME --mode label

NAME: lower case, no spaces, spelled the same every time (Manosh uses `manosh`).

1. **Idle, 60 s still.** Then, still labelled idle, 30 s of natural shifting on the spot: weight changes, small looks around. No kicks, no turns.
2. Press `2` **while already running**. **Run, 60 s+**: about 20 s walking, 20 s jogging, 20 s hard running. The pilot run was too gentle.
3. Press `1` **while still running**, then stop.
4. Press `m` (now in TAP mode). **Never skip step 3**: if the label is still "run", that person's run data is thrown away.

## 3. Actions (TAP mode)

Keys: `3` touch, `4` turn, `5` ground_shot, `6` volley.

- **Stand still 2 s before and after every rep**, at least 5 s from rep to rep.
- Operator: press the key **once**, right after the kick, within about 1 s. Pressing twice is dropped by the code, but a wrong key is not: write it down and delete that event row later.
- Only the labelled action between taps. No practice kicks, no spins, no pulling up socks. If the player does an extra kick or turn, **skip that rep and don't tap**.
- Do 10 of each, rest, then the next 10: not 40 in a row (tired kicks look different).

**The one agreed touch style:** a short forward push with the inside of the foot: small backswing, forward swing, foot lands. No pull-backs, no outside-of-foot touches. Do not add a body turn before it.

| Action | Do 40, mixed like this |
|---|---|
| touch | 20 normal, 10 soft, 10 quicker |
| turn | 20 turning left, 20 turning right, full body turn pivoting through the right leg |
| ground_shot | 15 normal, 10 soft, **15 as hard as possible** (low follow-through) |
| volley | 15 normal, **15 soft**, 10 hard (high leg) |

Why soft volleys and hard ground shots: if every volley is hard, the model may learn "fast = volley" instead of the swing angle.
Why both turn directions: all pilot turns went the same way, so the other way is untested. (Messi's actual turn directions should be agreed with P4.)

## 4. Before the person takes the sensor off

Press `q`, then:

    python sensors/tools/check_recording.py data/NAME_<datetime>_samples.csv
    python ml/dataset.py
    python ml/plot_windows.py

- Rate close to 500 Hz, few packets missing. **Some accelerometer saturation is normal.** Gyro saturation should be 0.
- `dataset.py` shows about 40 windows per action, and idle **and** run above 0. Read every `!` line. "stretch contains taps, not used" is normal for the last idle stretch only.
- Open `ml/figures/wide_<action>_<recording>.png`: each rep's peak should sit in the grey band's middle.
- If the sensor reboots or Wi-Fi drops for long, press `q`, check, and continue in a **new** recording with the same NAME. A new recording only for taps needs no new idle/run.

Bad recordings: move **both** CSV files into `data/discarded/`. Never commit `data/`; share via Google Drive.

## 5. When everyone is recorded

    python ml/train.py            # now leave-one-person-out
    python ml/power.py
    python ml/action_model.py     # speed check

Then run `python ml/live_test.py` and tune `ml/live_config.json`. Tell P3 that `model.joblib` changed.
