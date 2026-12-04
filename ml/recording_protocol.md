# Recording protocol (3 new people)

**Per person: about 30 minutes.** Two people: the **player** moves, the **operator** sits at the laptop and presses keys.

Do sections 1 to 5 in order for every person. Tick the boxes as you go.

## 0. Before the first person (decide once, as a team)

- **Ball or no ball?** If the hackathon uses a real ball, use one in **set 1 and set 4** of touch, ground_shot and volley (see section 4). Otherwise air kicks only.
- **Short on time?** Do **5 reps per set instead of 10** (20 per action). Keep all 3 people: more people matters more than more reps.
- Close `ml/live_test.py` and the backend. Only one program can use port 5005.

## 1. Mount the sensor and check it (2 min)

- [ ] Outer side of the **right** lower leg, 2-3 finger widths above the ankle bone. Component side facing **out**, Y arrow pointing **up** the leg. Strap tight: it must not slide or wobble. Strap the power bank and tape the USB plug (it came out on a ground shot).
- [ ] Power on. Keep the leg **still** for about 2 s while the LED is solid (gyro calibration).
- [ ] Short check recording. Stand still **10 s**, then press `q`:

      python sensors/tools/recorder.py --person check --outdir data/discarded --mode label

- [ ] Print the averages (use the file name the recorder showed):

      python -c "import pandas as pd,sys; print(pd.read_csv(sys.argv[1])[['ax','ay','az','gx','gy','gz']].mean().round(2))" data/discarded/check_<datetime>_samples.csv

  | Value | Good | If not |
  |---|---|---|
  | ay | +0.9 to +1.05 | about -1 = upside down; fix and repeat |
  | ax, az | within ±0.3 | near 1 = rotated; fix and repeat |
  | gx, gy, gz | within ±2 | power off and on, keep still while the LED is solid |

Redo this check if the strap is moved.

## 2. Start the real recording (player standing still)

    python sensors/tools/recorder.py --person NAME --mode label

NAME: lower case, no spaces, the same every time (Manosh uses `manosh`). Every row starts as **idle**.

## 3. Idle and run (LABEL mode, about 3 min)

The recorder starts in LABEL mode: a key sets the label for **everything from now on**.
Key `3` here means **"ignore this bit"**: it is not used for training.

| Step | Player | Operator presses |
|---|---|---|
| 1 | Stand still **60 s**, then **30 s** shifting on the spot (weight changes, looking around). No kicks, no turns. | nothing (already idle) |
| 2 | Gets ready to run | `3` (ignore: the first strides aren't clean running) |
| 3 | Once moving: **20 s walk, 20 s jog, 20 s hard run** | `2` (run) |
| 4 | Still running, then slows down and stops | `3` (ignore the slowing down) |
| 5 | Stands ready for actions | `m` (switch to TAP mode) |

Check the recorder's live line says **TAP** before going on.

## 4. Actions (TAP mode, about 20 min)

In TAP mode a key marks **one action at that moment**: `4` turn, `5` ground_shot, `6` volley, `3` touch.

**Operator: press the key once, as the foot lands** (or as the turn finishes). Not later: the code searches back up to 2.5 s.

Rules for every rep:
- Stand still **2 s** before and after, at least **5 s** from one rep to the next.
- Only the action. No practice kicks, no spins, no fixing socks between reps.
- Something went wrong (extra kick, wrong move)? **Don't press anything**, just do the rep again.
- Pressed the wrong key? Write down the time and the event number from the live line; delete that row from `_events.csv` later.

**Walk-in reps (set 4 of every action):** stand still, walk **2-3 steps**, do the action, stop and stand still. Walk only, no jogging.

### How to do each action

| Action | How |
|---|---|
| **touch** | Short forward push with the **inside** of the right foot: small backswing, swing forward, foot lands. No pull-backs, no outside-of-foot, no body turn before it. |
| **turn** | Full body turn (about 180°) pivoting through the right leg. **Left** = anticlockwise seen from above, **right** = clockwise. |
| **ground_shot** | Kick along the ground, low follow-through. |
| **volley** | Kick at about knee to waist height, leg swings high. |

**Soft / normal / hard:** soft = about half effort, normal = how you'd play, hard = as hard as you can.

### The 16 sets (10 reps each)

Go **down the list in order**. It rotates actions so the leg rests and no action is done 40 times in a row.

| # | Set | Key | What exactly |
|---|---|---|---|
| 1 | touch 1 | `3` | normal, standing *(ball, if using one)* |
| 2 | turn 1 | `4` | **left**, standing |
| 3 | ground_shot 1 | `5` | normal, standing *(ball)* |
| 4 | volley 1 | `6` | normal, standing *(ball)* |
| 5 | touch 2 | `3` | soft, standing |
| 6 | turn 2 | `4` | **right**, standing |
| 7 | ground_shot 2 | `5` | soft, standing |
| 8 | volley 2 | `6` | **soft**, standing |
| 9 | touch 3 | `3` | quick, standing |
| 10 | turn 3 | `4` | alternate left / right, standing |
| 11 | ground_shot 3 | `5` | **as hard as possible**, standing |
| 12 | volley 3 | `6` | hard, standing |
| 13 | touch 4 | `3` | normal, **walk-in** *(ball)* |
| 14 | turn 4 | `4` | alternate left / right, **walk-in** |
| 15 | ground_shot 4 | `5` | 5 normal + 5 hard, **walk-in** *(ball)* |
| 16 | volley 4 | `6` | 5 soft + 5 normal, **walk-in** *(ball)* |

Totals per person: 40 of each action; 20 left and 20 right turns; volleys 15 soft / 15 normal / 10 hard; ground shots 10 soft / 15 normal / 15 hard.

Why this mix:
- **Left and right turns:** every pilot turn went right, and left turns weren't detected. Messi's second turn is a left turn.
- **Soft volleys and hard ground shots:** otherwise the model learns "fast = volley" instead of the leg's swing. That's why weak volleys were called ground_shot.
- **Walk-ins:** on the day, players move between actions; standing-only data doesn't show that.

## 5. Check before the sensor comes off (3 min)

Press `q`, then:

    python sensors/tools/check_recording.py data/NAME_<datetime>_samples.csv
    python ml/dataset.py
    python ml/plot_windows.py

- [ ] Rate close to 500 Hz, few packets missing. Some accelerometer saturation is normal; **gyro saturation should be 0**.
- [ ] `dataset.py` shows about **40 windows per action**, and **idle and run both above 0**.
- [ ] Read every `!` line. Taps flagged as late or early: check that rep in the figure.
- [ ] Open `ml/figures/wide_<action>_<recording>.png`: each rep's peak sits in the middle of the grey band.

Problems:
- **Sensor rebooted or Wi-Fi dropped for long:** press `q`, run the checks, then start a **new** recording with the same NAME. Go straight to `m` (TAP mode) and carry on from the set you were on. No new idle/run needed.
- **Bad recording:** move **both** CSV files into `data/discarded/`.

## 6. After every person

- [ ] Upload that person's two CSV files to the team's Google Drive folder. **Never commit `data/`.**

## 7. When everyone is recorded (P2)

    python ml/train.py            # leave-one-person-out runs automatically
    python ml/power.py
    python ml/action_model.py     # speed check

Then real-sensor test with `python ml/live_test.py`, tune `ml/live_config.json`, commit the new `model.joblib` and figures, and tell P3 the model changed.
