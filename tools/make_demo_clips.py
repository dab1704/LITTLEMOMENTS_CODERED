"""Make 40 demo voice clips (day01.wav to day40.wav) from ONE consenting volunteer's recording.

LOCAL ONLY: this reads a file on this computer and writes files on this computer. It never uploads anything.
The audio files are never committed (the repo's .gitignore blocks *.wav and the folder is outside the repo).

The story (all clips are SYNTHETIC variations of one real recording, for a demo):
  * days 1 to 14: her own pitch variation and pace, plus a little random variation
  * days 15 to 40, getting stronger each day:
      - pitch contour flattened around her mean, down to 40 percent of the deviation by day 40
      - speech slowed by up to 20 percent
      - pauses lengthened (up to about three times as long by day 40)
      - level lowered by up to 4 dB
Every clip is checked with the real voice v2 analyse_clip (read only: this script never changes that code).

Run from the repo root:  python tools/make_demo_clips.py
"""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import parselmouth
from parselmouth.praat import call

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SOURCE = Path(r"C:\Users\Debangshu Banerjee\Desktop\demo_mom.wav")
OUT = Path(r"C:\Users\Debangshu Banerjee\Desktop\demo_voice\clips")
DAYS = 40
STEADY_UNTIL = 14          # days 1 to 14 stay near her own voice
PITCH_END = 0.40           # share of the pitch deviation left on day 40
SLOW_END = 0.20            # speech up to 20 percent slower on day 40
PAUSE_END = 2.0            # pauses up to 3 times as long on day 40
QUIET_END_DB = 4.0         # up to 4 dB quieter on day 40
SEED = 4040                # the same clips every run
MIN_PAUSE_S = 0.2


def progress(day):
    """0 until day 14, then 0 to 1 by day 40."""
    return min(1.0, max(0.0, (day - STEADY_UNTIL) / (DAYS - STEADY_UNTIL)))


def pauses_of(sound):
    """Quiet stretches (start, end in seconds) of at least 0.2 s, using the same idea as the voice v2 gate."""
    intensity = sound.to_intensity(minimum_pitch=100, time_step=0.01)
    level, times = intensity.values[0], intensity.xs()
    quiet = level < np.percentile(level, 10) + 12.0
    found, start = [], None
    for i, is_quiet in enumerate(quiet):
        if is_quiet and start is None:
            start = times[i]
        if start is not None and (not is_quiet or i == len(quiet) - 1):
            if times[i] - start >= MIN_PAUSE_S:
                found.append((float(start), float(times[i])))
            start = None
    return found


def make_clip(sound, pauses, day, rng):
    f = progress(day)
    # small random variation on every day, so no two days are identical
    pitch_scale = (1 - (1 - PITCH_END) * f) * (1 + rng.gauss(0, 0.02))
    slow = (1 + SLOW_END * f) * (1 + rng.gauss(0, 0.01))
    pause_stretch = 1 + PAUSE_END * f
    gain_db = -QUIET_END_DB * f + rng.gauss(0, 0.3)

    low, high = sound.xmin, sound.xmax
    manipulation = call(sound, "To Manipulation", 0.01, 100, 500)

    # 1. flatten the pitch contour around her mean (in semitone steps: f_new = mean * (f / mean) ** scale)
    tier = call(manipulation, "Extract pitch tier")
    count = call(tier, "Get number of points")
    times = [call(tier, "Get time from index", i + 1) for i in range(count)]
    values = np.array([call(tier, "Get value at index", i + 1) for i in range(count)])
    mean_hz = float(np.exp(np.mean(np.log(values))))
    new_tier = call("Create PitchTier", "flat", low, high)
    for t, v in zip(times, values):
        call(new_tier, "Add point", t, float(mean_hz * (v / mean_hz) ** pitch_scale))
    call([new_tier, manipulation], "Replace pitch tier")

    # 2. slow the speech, and stretch the pauses a little more than the speech
    duration = call("Create DurationTier", "pace", low, high)
    edge = 0.005
    call(duration, "Add point", low, slow)
    for start, end in pauses:
        call(duration, "Add point", max(low, start - edge), slow)
        call(duration, "Add point", start, slow * pause_stretch)
        call(duration, "Add point", end, slow * pause_stretch)
        call(duration, "Add point", min(high, end + edge), slow)
    call(duration, "Add point", high, slow)
    call([duration, manipulation], "Replace duration tier")

    out = call(manipulation, "Get resynthesis (overlap-add)")
    out.values[:] = out.values * (10 ** (gain_db / 20))      # lower the level
    out = out.resample(16000)
    peak = float(np.max(np.abs(out.values)))
    if peak > 0.98:                                           # never clip when the file is written
        out.values[:] = out.values * (0.98 / peak)
    return out


def main():
    if not SOURCE.exists():
        sys.exit(f"Source recording not found: {SOURCE}")
    sound = parselmouth.Sound(str(SOURCE))
    if sound.n_channels > 1:
        sound = sound.convert_to_mono()
    if sound.duration < 15:
        sys.exit(f"STOP: the source is only {sound.duration:.1f} s. Every clip must be at least 15 s. Please record a longer one.")
    OUT.mkdir(parents=True, exist_ok=True)
    pauses = pauses_of(sound)
    print(f"Source {sound.duration:.1f} s, {len(pauses)} pauses found. Writing to {OUT}")

    from backend.voice.v2.analyse import analyse_clip
    from backend.voice.v2.audio import MIN_LEVEL_RANGE_DB, extract_features, load_sound, measure_gates

    rng = random.Random(SEED)
    baseline, problems = [], []
    start_day = datetime.now() - timedelta(days=DAYS)
    print("day  secs  level_range  usable  pitch  pause  rate  energy")
    for day in range(1, DAYS + 1):
        path = OUT / f"day{day:02d}.wav"
        make_clip(sound, pauses, day, rng).save(str(path), "WAV")

        # the real checks. The first 5 clips have no baseline yet, so analyse_clip abstains with
        # "baseline_below_5_clips" for them; their gates and four features must still pass.
        gates = measure_gates(as_sound := load_sound(str(path)))
        result = analyse_clip(str(path), baseline)
        measured = bool(result["features"])
        ok = gates["ok"] and gates["duration_s"] >= 15 and gates["level_range_db"] >= MIN_LEVEL_RANGE_DB and (
            result["usable"] or (result["abstain_reason"] == "baseline_below_5_clips" and measured))
        features = result["features"] or extract_features(as_sound, gates)
        if not ok:
            problems.append((day, result["abstain_reason"] or gates["reason"]))
        usable = result["usable"] or (result["abstain_reason"] == "baseline_below_5_clips" and measured)
        baseline.append({"usable": usable, "features": features, "p_voice_concern": result["p_voice_concern"],
                         "recorded_at": start_day + timedelta(days=day)})
        print(f"{day:3d}  {gates['duration_s']:4.1f}  {gates['level_range_db']:6.1f} dB  {str(usable):6}  "
              f"{features['pitch_spread_st']:5.2f}  {features['pause_share']:.3f}  {features['speech_rate']:.2f}  {features['energy_db']:6.1f}")

    if problems:
        sys.exit(f"STOP: these days did not pass the checks: {problems}")
    print(f"\nAll {DAYS} clips are at least 15 s, pass the {MIN_LEVEL_RANGE_DB:.0f} dB level-range gate and were measured by analyse_clip.")
    print("Days 1 to 5 show 'usable' because analyse_clip only abstains on them for lack of a baseline yet.")
    print("Next: python tools/post_demo_clips.py")


if __name__ == "__main__":
    main()
