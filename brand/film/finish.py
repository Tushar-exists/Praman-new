"""Joins the scenes, adds the sound, and puts the films into the site.

    uv run python brand/film/finish.py

The sound is made here from noise: a tap for each key and click, and a marker stroke for a proof."""

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

RATE = 48000
HERE = Path(__file__).parent
OUT, SITE = HERE / "out", HERE.parents[1] / "web/public/film"
noise = np.random.default_rng(7).standard_normal


def soft(sound: np.ndarray, width: int) -> np.ndarray:
    """Takes the sharp highs away."""
    return np.convolve(sound, np.hanning(width) / np.hanning(width).sum(), "same")


def tap(seconds: float, width: int, loud: float, tone: float) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    body = soft(noise(t.size), width) * 3 + 0.35 * np.sin(2 * np.pi * tone * t)
    return loud * body * np.exp(-t * 5.5 / seconds) * np.minimum(1, t / 0.0008)


def stroke() -> np.ndarray:
    t = np.linspace(0, 1, int(RATE * 0.5))
    return 0.16 * soft(noise(t.size), 9) * np.sin(np.pi * t**0.7) ** 2


def track(name: str) -> Path:
    found = json.loads((OUT / f"{name}-sounds.json").read_text())
    sound = np.zeros(int(RATE * found["seconds"]))
    for number, event in enumerate(found["sounds"]):
        kind = event["name"]
        if kind == "mark":
            one = stroke()
        elif kind == "click":
            one = tap(0.05, 15, 0.16, 190)
        else:  # no two keys sound quite the same
            one = tap(0.035, 13 + number % 5 * 2, 0.05 + number % 3 * 0.01, 260 + number % 7 * 25)
        start = int(event["at"] * RATE)
        one = one[: max(0, sound.size - start)]
        sound[start : start + one.size] += one
    path = OUT / f"{name}.wav"
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def ffmpeg(*orders) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, orders)], check=True)


SMALL = ["-c:v", "libx264", "-preset", "slow", "-movflags", "+faststart"]
COLOUR = "scale=out_range=tv,format=yuv420p"  # the range that every player understands


def main() -> None:
    SITE.mkdir(parents=True, exist_ok=True)
    scenes = ["-f", "concat", "-safe", "0", "-i", OUT / "teaser-scenes.txt"]
    sound = ["-i", track("teaser"), "-c:a", "aac", "-b:a", "128k"]
    ffmpeg(*scenes, *sound, "-vf", COLOUR, *SMALL, "-crf", "20", SITE / "teaser.mp4")
    ffmpeg(
        "-ss", "7.6", "-i", SITE / "teaser.mp4", "-frames:v", "1", "-q:v", "3", SITE / "teaser.jpg"
    )
    # The scene with the switch also stands alone on the home page, without sound.
    switch = OUT / "teaser-2.mp4"
    half = ["-vf", f"scale=1440:-2,fps=30,{COLOUR}", "-an"]
    ffmpeg("-i", switch, *half, *SMALL, "-crf", "24", SITE / "switch.mp4")
    ffmpeg(
        "-sseof",
        "-1.2",
        "-i",
        switch,
        "-frames:v",
        "1",
        "-vf",
        "scale=1440:-2",
        SITE / "switch.jpg",
    )


if __name__ == "__main__":
    main()
