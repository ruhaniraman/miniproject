# Foot sensors — hardware, firmware and tools

## Setup

1. In `firmware/foot_sensor/`, copy `secrets.example.h` to `secrets.h`.
2. Fill in your hotspot name, password and laptop IP in `secrets.h`. It is gitignored, so never commit it.
3. Flash with Arduino IDE (board: **ESP32 Dev Module**, upload speed **115200**).

```
foot-sensors/
├── firmware/foot_sensor/foot_sensor.ino   ESP32 firmware (flash twice: FOOT "L" and "R")
└── tools/
    ├── fake_foot.py        fake sensors (synthetic or CSV replay) for teammates
    ├── recorder.py         record both feet to CSV + keyboard labels/taps
    └── check_recording.py  verify 500 Hz, jitter, drops, saturation in a recording
```

## System overview

```
  LEFT FOOT UNIT                                  RIGHT FOOT UNIT (identical, FOOT="R")
 ┌───────────────────────────────┐
 │ LiPo 3.7V ─ TP4056 ─ switch ─ MT3608(5.0V) ─► ESP32 VIN
 │                                               │
 │ MPU6050 ◄─I2C 400kHz─ samplerTask (500 Hz, core 1, prio 5)
 │                          │ 25 samples = 1 block (+seq)
 │                          ▼
 │                     FreeRTOS queue (20 blocks = 1 s buffer)
 │                          ▼
 │                     loop(): JSON → UDP  (20 packets/s)
 └──────────────────────────┼────┘
                            ▼  Wi-Fi (phone hotspot, 2.4 GHz)
                 Laptop UDP :5005 ──► recorder.py  (data collection)
                                  └─► backend      (live game)   ← only ONE of them at a time
```

## Flashing (Arduino IDE)

1. Boards Manager → install **esp32 by Espressif** (2.x or 3.x both work). Board: **ESP32 Dev Module**.
2. Set `WIFI_SSID`, `WIFI_PASSWORD` and `LAPTOP_IP` in `secrets.h` (see Setup), and `FOOT` at the top of `foot_sensor.ino`.
3. Flash unit 1 with `FOOT = "L"`, then change to `"R"` and flash unit 2. **Put a label on each board.**
4. Serial Monitor at **115200** baud.

Boot sequence: LED solid (≈2 s) = gyro calibration, **keep it still** → LED fast blink = joining Wi-Fi → LED slow blink = streaming.

---

## Test plan

Do the stages in order. Each one isolates one part, so if something fails, you know where to look.

### Stage 0 — Laptop only (no hardware)
1. Terminal A: `python tools/recorder.py --person test`
2. Terminal B: `python tools/fake_foot.py`
3. Expect `L: 20.0pkt/s 500Hz drop 0 | R: 20.0pkt/s 500Hz drop 0`. Press `m`, `2`, `m`, `5` and check the label and tap counters change.
4. Press `q`, then run `python tools/check_recording.py data/test_..._samples.csv`. Expect a rate of ≈500 Hz for both feet.
   ✅ Pass = your laptop side works. Give teammates `fake_foot.py` now so they're not blocked on you.

### Stage 1 — One unit on USB, sensor only
1. Flash L. Open the Serial Monitor. Check for `[MPU] OK` and the three `[CAL]` lines (offsets are usually within ±5 dps, std < 0.3 dps).
2. Every second you should see `rate=500.0 Hz`, `i2cErr=0`, `resync=0`.
3. `maxLate` is how late the worst sample was taken in that second. Anything under a few hundred µs is fine. It must stay well below 2000 µs.
   ✅ Pass = sampling is stable before Wi-Fi is involved.

### Stage 2 — One unit streaming
1. Turn on the hotspot (2.4 GHz!) and connect the laptop. Run `ipconfig` and check `LAPTOP_IP` matches.
2. Serial should show `WiFi=CONNECTED`, `pkts=20.0/s`, and `fail=0`.
3. Run the recorder. The L foot should show 20 pkt/s, 500 Hz and `drop 0`.
4. **Verify 500 Hz properly:** record 60 s, then run `check_recording.py`:
   - `sample rate` should be 500 ± 0.5 Hz. The ESP32 crystal is accurate to about ±0.01 %, and the scheduler uses a fixed grid, so the long-run rate is exact.
   - `dt in 1.9–2.1 ms` should be > 99 %.
   - `gaps > 3 ms` should be 0 (each gap is a missed I2C read or a resync).
5. **Dropped packets:** `packets missing` should be < 1 % at normal distance. Then walk the unit to the far end of the ground while recording, and stop where drops climb above about 2 %. That is your usable range.

### Stage 3 — Both feet at once, on battery
1. Unplug USB. Power both units from their LiPos via the slide switches.
2. The recorder must show **both** feet at about 20 pkt/s and 500 Hz, with stable drop counts.
3. **Sync check (clap test):** start with `--pc-time`, stand still for 3 s, then **stamp both feet together hard 3 times**. Both feet should show spikes in `az` within about 50 ms of each other on the `pc_time` axis. This proves L and R can be aligned even though each board has its own `micros()` clock.
4. **Endurance:** stream both feet for 15 min with no `reboots` and no brownout messages. Note the battery voltage before and after. Expect roughly 3–4 h per charge, but measure it.

### Stage 4 — Real movements
Record each person doing 10× of each action. Use TAP mode, pressing the key at each kick, so the ML teammate gets clean event timestamps.

---

## Mounting checklist (identical axes on both feet)

The GY-521 has the X and Y arrows printed on it. Z points **out of the component side**.

- [ ] Mount the MPU6050 **on top of the foot** (laces/instep), never under the sole, because ball impact and stamping would crush it.
- [ ] **Component side facing UP** (away from the shoe), so Z points up.
- [ ] **X arrow points toward the toes** and runs along the middle line of the foot, not angled.
- [ ] Same spot on both shoes. Mark it with tape and take a photo.
- [ ] The sensor must be **rigid** against the shoe (velcro strap + tape, or a 3D-printed clip). Any wobble shows up as fake vibration in the data.
- [ ] ESP32 + battery go in an ankle pouch or strap. Leave a little slack in the IMU wires and tape them down so a kick can't pull them out.
- [ ] Sanity check each foot with the recorder running and the person standing:
  - standing flat → `az ≈ +1.0 g`, `ax ≈ 0`, `ay ≈ 0`
  - lift toes (heel on ground) → `ax` goes **positive** and `gy` is briefly **negative**
  - point toes down → `ax` goes **negative**
  - If either foot disagrees, it is mounted rotated. Fix the mounting, not the code.

Note for the ML teammate: with identical mounting, **+Y points to the left on both feet**. On the right foot that is the inside of the foot; on the left foot it is the outside. To train one model for both feet, mirror the left foot: negate `ay`, `gx`, `gz`.

---

## Common problems and fixes

### Windows Firewall blocks UDP (ESP shows `pkts=20/s` but recorder shows nothing)
- The first time Python listens, Windows shows a popup. Tick **both Private and Public** and click Allow.
- Phone hotspots are often marked as a *Public* network, which blocks inbound traffic. Fix it either way:
  - Settings → Network & Internet → Wi-Fi → (hotspot) → **Network profile: Private**, or
  - Admin PowerShell: `New-NetFirewallRule -DisplayName "Foot sensors UDP 5005" -Direction Inbound -Protocol UDP -LocalPort 5005 -Action Allow`
- To test, run `fake_foot.py --host <laptop IP>` from **another** laptop or phone on the hotspot. Localhost traffic does not go through the firewall, so testing from the same laptop proves nothing.

### ESP32 brownout when Wi-Fi starts (`Brownout detector was triggered`, reboot loop)
Wi-Fi transmit draws spikes of about 400 mA, which can briefly pull VIN down.
- **Set the MT3608 to 5.0 V with a multimeter BEFORE connecting the ESP32.** It can output up to 28 V and will kill the board.
- Solder a **470–1000 µF electrolytic + 100 nF ceramic** across VIN–GND close to the ESP32. This is the main fix.
- Use short, thick power wires. Breadboard and thin jumper-wire resistance alone can cause brownouts.
- Charge the battery. Brownouts get worse below about 3.5 V.
- Still happening? Lower `WIFI_TX_POWER` to `WIFI_POWER_15dBm`. This costs some range.
- The firmware already calibrates the gyro **before** turning on Wi-Fi, so the two big current events don't overlap.
- Don't disable the brownout detector. It hides the problem and can corrupt flash.
- When flashing over USB, switch the battery **off** to be safe.

### I2C read errors (`i2cErr` rising, `[MPU] init failed`, `reinit` > 0)
- Loose jumper wires are the most common cause, and kicking makes it worse. **Solder** the wires, or at least hot-glue the Dupont connectors.
- Keep the IMU wires short (< 30 cm). Long wires plus 400 kHz means bad signal edges. You can't drop to 100 kHz, because a 14-byte read would then take about 1.6 ms of the 2 ms budget.
- Check the pins: SDA → GPIO21, SCL → GPIO22. Swapped SDA/SCL is very common.
- If WHO_AM_I prints 0x70/0x72/0x98, you have a clone chip. It still works.
- Unstable at 3.3 V? Move GY-521 VCC to **VIN (5 V)**. The board has its own 3.3 V regulator, and its I2C pull-ups stay at 3.3 V, so this is safe for the ESP32.
- The firmware re-initialises the sensor automatically after 50 failed reads in a row (100 ms).

### Phone hotspot gives the laptop a different IP
- Run `ipconfig` after every reconnect and check the Wi-Fi adapter's IPv4 against `LAPTOP_IP`. `recorder.py` also prints the laptop's IPs at startup.
- **Typical subnets:** iPhone 172.20.10.x, older Android 192.168.43.x, newer Android random (e.g. 10.x.x.x).
- **Most reliable fix:** give the laptop a **static IP** inside the hotspot subnet. Go to Wi-Fi adapter → Properties → IPv4 and set, for example, 172.20.10.12, mask 255.255.255.240 (iPhone), gateway 172.20.10.1. Pick an address the phone is unlikely to hand out. Remember to switch back to DHCP after the event.
- Use the **same phone** for testing and on demo day.

### Other things that will bite you
- **ESP32 can't see the hotspot (`NO_SSID`)**: the ESP32 only supports 2.4 GHz. On iPhone, turn on *Maximize Compatibility*. On Android, set the hotspot band to 2.4 GHz.
- **Port already in use**: the backend and `recorder.py` both listen on 5005. Run only one at a time.
- **`t_us` wraps** after 71.6 min of uptime (32-bit `micros()`). `check_recording.py` and `fake_foot.py` handle it, and the backend must too: use `(b - a) % 2**32`.
- **The two feet have unrelated `t_us`**, because each board's clock starts at its own boot. Align them using `pc_time` (recorder `--pc-time`) or the `L_t_us_est`/`R_t_us_est` columns in the events CSV.
- **Tap timestamps are approximate** (human reaction is about 0.2–0.3 s). Look for the actual peak within ±0.5 s of each tap when cutting training windows.
