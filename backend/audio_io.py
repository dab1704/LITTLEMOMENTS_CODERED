"""Audio file helpers shared by the voice routes."""
import shutil
import subprocess
from pathlib import Path


def convert_to_wav(path, folder):
    """Make a wav COPY with ffmpeg. The original file is not changed."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not installed")
    copy = Path(folder) / "converted.wav"
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-protocol_whitelist", "file", "-i", str(path),
         "-vn", "-ac", "1", "-ar", "16000", str(copy)],
        capture_output=True, timeout=60,
    )
    if done.returncode != 0:
        raise ValueError("could not read this audio file")
    return copy
