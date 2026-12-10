"""Run the pitch analysis on the real recordings and print a table.

Run from the project folder:  python -m backend.voice.try_real
The originals are only read. analyze_clip converts a temporary COPY to wav.
"""
from pathlib import Path

from backend.voice.pitch import analyze_clip

VOICE_FOLDER = Path(__file__).parents[2] / "data" / "voice"
TONES = {"excited": "positive", "happy": "positive", "sad": "sad"}
SAME_SPEAKER = {"telugumomo": "telugumom"}
DISCLAIMER = (
    "These are acted tones from different speakers and devices. "
    "Numbers are a tool check, not evidence of depression."
)


def report(folder=VOICE_FOLDER):
    """Return the whole report as one piece of text."""
    lines = [f"{'filename':24} {'duration_s':>10} {'voiced':>7} {'spread':>7}  {'ok':5}  reason"]
    speakers = {}   # speaker -> {"positive": [spreads], "sad": [spreads]}
    for file in sorted(Path(folder).glob("*")):
        if file.suffix.lower() not in (".ogg", ".mp4", ".wav"):
            continue
        r = analyze_clip(file)
        spread = r["pitch_spread_semitones"]
        shown = "-" if spread is None else f"{spread:.3f}"
        lines.append(
            f"{file.name:24} {r['duration_s']:10.2f} {r['voiced_fraction']:7.3f} {shown:>7}"
            f"  {str(r['ok']):5}  {r['reason']}"
        )
        name, _, tone = file.stem.partition("_")
        name = SAME_SPEAKER.get(name, name)
        tones = speakers.setdefault(name, {"positive": [], "sad": []})
        if r["ok"] and tone in TONES:     # poor clips are never compared
            tones[TONES[tone]].append(spread)

    lines += ["", f"{'speaker':12} {'positive':>8} {'sad':>7}  sad compared with positive"]
    for name, tones in speakers.items():
        average = {t: sum(v) / len(v) if v else None for t, v in tones.items()}
        positive, sad = average["positive"], average["sad"]
        change = "no comparison (needs a good clip of each)"
        if positive and sad is not None:
            change = f"{(sad - positive) / positive:+.1%}"
        positive = "-" if positive is None else f"{positive:.3f}"
        sad = "-" if sad is None else f"{sad:.3f}"
        lines.append(f"{name:12} {positive:>8} {sad:>7}  {change}")
    return "\n".join(lines + ["", DISCLAIMER])


if __name__ == "__main__":
    print(report())
