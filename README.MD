# 📱 Mobile Movement Replayer

Record real touch gestures from an Android device — then replay them automatically over ADB.

Built for phones with **broken or partially working touchscreens**, where you need to drive the UI without being able to tap the glass reliably.

---

## Structure

```bash
mobile-movement-replayer/
├── recorder_final.py
├── replay_final.py
├── README.md
├── requirements.txt
├── .gitignore
└── LICENSE

```

---

## 🧠 What it does

Mobile Movement Replayer (MMR) is a two-script toolkit:

| Script | Role |
|---|---|
| `recorder_final.py` | Streams raw kernel touch events off the phone with `adb shell getevent`, parses them into **taps** and **swipes**, and writes a clean CSV. |
| `replay_final.py` | Reads that CSV, converts raw digitizer coordinates → screen pixels, and re-issues each gesture with `adb shell input tap/swipe`. |

No real-time control. It's a *record → replay* loop:

```
┌────────────────┐    USB / ADB    ┌──────────────────────┐
│  Broken phone  │◄───────────────►│   Your PC            │
│                │                 │                      │
│  getevent ─────┼── raw events ──►│ recorder_final.py    │──► sim_log.csv
│                │                 │                      │
│  input tap ────┼◄── gestures ────│ replay_final.py      │◄── sim_log.csv
│  input swipe   │                 │                      │
└────────────────┘                 └──────────────────────┘
```

---

## ❓ Why this exists

A phone with a cracked digitizer is often still perfectly usable — the SoC, the display, and Wi-Fi all work. Only the *touch layer* is dead.

If you can get **one** successful interaction onto the device (or USB debugging was already on), you can drive everything else from a keyboard. MMR makes that practical:

- You physically poke the screen (or use a working corner) to perform a gesture **once**.
- The tool records it as numbers.
- You replay it forever after.

Use cases: bootstrapping a phone, automating a repetitive tap sequence, testing on a device whose touch panel is flaky, or setting up a device you can only half-touch.

---

## ⚠️ The one hard requirement

**USB debugging must already be enabled and this PC must already be authorized.**

`adb` cannot turn on Developer Options for you — authorization requires tapping *"Allow USB debugging"* on the device screen. If the phone is locked out of that dialog, MMR **cannot help you**; you'd need another route (OTG mouse, scrcpy via a previously-authorized key, recovery, etc.).

Verify:

```bash
adb devices
# List of devices attached
# 1A2B3C4D5E    device        <-- good
# 1A2B3C4D5E    unauthorized  <-- bad, you must tap Allow
```

---

## ✅ Requirements

- **Python 3.8+** — standard library only, nothing to `pip install`
- **Android platform-tools** (`adb` on your `PATH`)
- A USB cable that isn't charge-only

---

## 🛠️ Setup

### 1. Install ADB

| OS | Command |
|---|---|
| Windows | `winget install Google.PlatformTools` — or grab the [official zip](https://developer.android.com/tools/releases/platform-tools) and drop `adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll` next to the scripts |
| macOS | `brew install android-platform-tools` |
| Linux | `sudo apt install adb` / `sudo dnf install android-tools` |

### 2. (Windows) About Zadig

You usually **do not** need [Zadig](https://zadig.akeo.ie/). It's only useful when Windows refuses to bind any driver at all to the ADB interface. Zadig installs **WinUSB**, which *replaces* Google's ADB driver and can make `adb` stop seeing the phone.

If you already ran Zadig and now `adb devices` is empty: open **Device Manager** → find the phone → **Uninstall device** (check *Delete the driver software*) → unplug/replug.

### 3. Sanity check

```bash
adb shell getevent -lp      # should print a huge list of input devices
adb shell wm size           # prints "Physical size: 1080x2340"
```

---

## 🚀 Usage

### Recording

```bash
# Auto-detect the touch device
python recorder_final.py

# Be explicit about the device and the output file
python recorder_final.py /dev/input/event2 my_gestures.csv
```

Arguments are order-independent — anything ending in `.csv` is the output file, anything starting with `/dev/input/` is the device.

Then **touch the phone normally**. Every finger-down → finger-up cycle is captured:

```
🔴 RECORDER ACTIVE on '/dev/input/event2'.
💾 Saving to: sim_log_2025-01-14_19-32-04.csv
   Press Ctrl+C to stop.
------------------------------
[TAP] 2048,1320
[SWIPE] 2010,1800 -> 1890,600
```

Stop with `Ctrl+C`. The CSV is flushed after every gesture, so a crash never loses more than one action.

### Replaying

```bash
python replay_final.py sim_log_2025-01-14_19-32-04.csv
```

A 3-second countdown, then the gestures fire in order, honouring the original inter-gesture delays.

---

## 📄 CSV format

```csv
Timestamp,Gesture,StartX,StartY,EndX,EndY,Duration(s),DelaySinceLast(s)
2025-01-14 19:32:04.118,👆 Tap,2048,1320,,,0.082,0.000
2025-01-14 19:32:07.902,↔️ Swipe,2010,1800,1890,600,0.412,3.702
```

| Column | Meaning |
|---|---|
| `Timestamp` | Wall-clock time the gesture **ended** |
| `Gesture` | `👆 Tap` or `↔️ Swipe` (space-separated so it's easy to parse) |
| `StartX` / `StartY` | **Raw digitizer** coordinates on finger-down (not pixels!) |
| `EndX` / `EndY` | Raw coordinates at finger-up — blank for taps |
| `Duration(s)` | Finger-down → finger-up, seconds |
| `DelaySinceLast(s)` | Gap between the previous gesture's end and this one's start |

> ⚠️ Coordinates are **raw `ABS_MT_POSITION_*` values** (typically `0…4095`), not screen pixels. `replay_final.py` does the conversion. Never edit these by hand into pixels.

---

## 🎛️ Calibration

All of this lives in the `🔧 CALIBRATION SETTINGS` block at the top of `replay_final.py`.

```python
SCREEN_WIDTH_PIXELS  = 1080
SCREEN_HEIGHT_PIXELS = 2340
RAW_MAX_X = 4095
RAW_MAX_Y = 4095
```

### Screen size

```bash
adb shell wm size
# Physical size: 1080x2340   -> use these numbers
```

### Raw coordinate maximum

```bash
adb shell getevent -lp /dev/input/event2
```

Find the block that mentions `ABS_MT_POSITION_X` / `ABS_MT_POSITION_Y`:

```
ABS (0003): ABS_MT_POSITION_X  : value 0, min 0, max 4095, fuzz 0, flat 0, resolution 0
```

`max` is your `RAW_MAX_X` (and the Y line gives `RAW_MAX_Y`). **Not every phone is 4095** — many newer panels use 0–32767 or 0–1080. Getting this wrong makes every replay land in the wrong place.

### Swipe tuning

```python
PLAYBACK_SPEED       = 0.85   # global speed multiplier for delays
STABILIZATION_DELAY  = 0.1    # pause after each gesture
MIN_SWIPE_TIME       = 165    # milliseconds — the fast-flick floor
SWIPE_SPEED_FACTOR   = 0.4    # ms of swipe time per pixel of travel
```

Swipe duration is **distance-aware**:

```
final_duration = max(MIN_SWIPE_TIME, distance_px * SWIPE_SPEED_FACTOR)
```

- A 100 px flick → `100 × 0.4 = 40 ms` → clamped up to **165 ms**
- A 900 px drag → `900 × 0.4 = 360 ms` → used as-is

Short gestures stay snappy; long drags don't get rejected by the app because they moved 900 px in 40 ms.

### Screen rotation

Raw coordinates are rotation-dependent. **Record and replay with the phone in the same orientation.** If you record in portrait and replay in landscape, everything is rotated 90°.

---

## 🧩 Known limitations

- **Not real-time.** Record, then replay. No live remote control.
- **Timestamps are PC-side.** Delays come from `time.time()` when the Python process *reads* the line, not from the kernel timestamp in the `[ 1234.567890]` prefix. Fast gestures can be a few tens of ms off.
- **Single-touch only.** No pinch, no multi-finger, no long-press detection (a long hold is recorded as a tap with a long duration, then replayed as an instant tap).
- **Fixed coordinate range.** `RAW_MAX_X/Y` is a constant, not auto-detected per device.
- **`input swipe` resolution is coarse.** Android's input injector has its own timing granularity; sub-100 ms swipes are unreliable.
- **Rotation, gesture nav, and per-app sensitivity** all affect whether a replayed swipe is *interpreted* the same way as the original.

---

## 🗺️ Roadmap

- [ ] Parse kernel timestamps from `getevent -lt` instead of PC wall-clock
- [ ] Auto-read `RAW_MAX_X/Y` from `getevent -lp`
- [ ] Auto-read screen size from `adb shell wm size`
- [ ] Multi-touch capture (track `ABS_MT_SLOT` / `ABS_MT_TRACKING_ID`)
- [ ] Long-press as a first-class gesture
- [ ] `--loop` flag for replaying a macro indefinitely
- [ ] Live "passthrough" mode: keyboard → ADB input

---

## 📚 More docs

- [`HOW_IT_WORKS.md`](HOW_IT_WORKS.md) — deep dive into the `getevent` event stream and the coordinate math
- [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) — symptom → cause → fix

---

## 🤝 Contributing

Issues and PRs welcome. If you're reporting a detection bug, please paste the **first 500 characters** of `adb shell getevent -lp` — device naming varies wildly across OEMs and that output is the only way to diagnose it.

---

## ⚖️ Legal / ethics

Use Mobile Movement Replayer on **hardware you own or are authorised to test**. It is a debugging and accessibility tool for broken devices, not a way to drive someone else's phone. Automated input against services may violate their terms — you're responsible for how you use it.

---

## 📜 License

MIT — see [LICENSE](LICENSE).