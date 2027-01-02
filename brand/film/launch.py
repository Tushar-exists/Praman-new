"""Joins the launch film and makes its music. Every sound is computed here, nothing is sampled.

uv run python brand/film/launch.py"""

import json
import wave

import numpy as np
from finish import COLOUR, OUT, RATE, SMALL, ffmpeg, noise, soft, stroke, tap

BAR = 2.2  # as in launch.js
BEAT = BAR / 4
# One chord for each bar, as notes counted from A2: it opens up when the proof arrives.
CHORDS = [
    (0, 7, 12, 15), (0, 7, 12, 15), (-4, 8, 12, 15), (-4, 8, 12, 15),
    (-2, 5, 10, 14), (3, 10, 15, 19), (3, 10, 15, 19), (-2, 10, 14, 17), (3, 10, 15, 22),
]  # fmt: skip


def hertz(note: float) -> float:
    return 110 * 2 ** (note / 12)


def times(seconds: float) -> np.ndarray:
    return np.arange(int(RATE * seconds)) / RATE


def pad(note: float, seconds: float) -> np.ndarray:
    """A soft chord voice: a few overtones, slightly apart in the two ears."""
    t = times(seconds)
    shape = np.minimum(1, t / 0.5) * np.minimum(1, (seconds - t) / 0.7)
    sides = [
        sum(np.sin(2 * np.pi * hertz(note) * k * apart * t + k) / k**2.1 for k in range(1, 7))
        for apart in (0.9975, 1.0025)
    ]
    return np.stack(sides, 1) * shape[:, None]


def pluck(note: float) -> np.ndarray:
    t = times(0.9)
    tone = np.sin(
        2 * np.pi * hertz(note) * t + 1.6 * np.exp(-t * 16) * np.sin(4 * np.pi * hertz(note) * t)
    )
    return tone * np.exp(-t * 6.5) * np.minimum(1, t / 0.002)


def kick(deep: float = 46, long: float = 0.5) -> np.ndarray:
    t = times(long)
    return np.sin(2 * np.pi * (deep * t + 5 * (1 - np.exp(-t * 26)))) * np.exp(-t * 4 / long)


def hat() -> np.ndarray:
    t = times(0.06)
    hiss = noise(t.size)
    return (hiss - soft(hiss, 9)) * np.exp(-t * 75)


def rush(seconds: float, peak: float) -> np.ndarray:
    """Air: noise that opens towards its peak and closes after it."""
    t = np.linspace(0, 1, int(RATE * seconds))
    hiss = noise(t.size)
    loud = np.where(t < peak, (t / peak) ** 2.4, ((1 - t) / (1 - peak)) ** 1.8)
    return (soft(hiss, 41) * 5 * (1 - loud) + soft(hiss, 9) * 2 * loud) * loud


def music(at: dict) -> np.ndarray:
    size = int(RATE * at["seconds"])
    wet, dry = np.zeros((size, 2)), np.zeros((size, 2))

    def put(track, when, sound, loud=1.0, side=0.0):
        start = int(when * RATE)
        sound = sound[: max(0, size - start)] * loud
        if sound.ndim == 1:
            sound = sound[:, None] * np.array([1 - max(0, side), 1 + min(0, side)])
        track[start : start + len(sound)] += sound

    for bar, chord in enumerate(CHORDS):
        when = bar * BAR
        for note in chord:
            put(wet, when, pad(note, BAR + 0.7), 0.045)
        put(wet, when, pad(chord[0] - 12, BAR + 0.3), 0.09)
        if when + BAR > at["flash"]:
            break
        for step in range(8):  # the small bells come in with the product, and stop for the logo
            moment = when + step * BEAT / 2
            if at["icon"] < moment < at["mark"] - 0.2:
                put(wet, moment, pluck(chord[(step * 3) % 4] + 24), 0.05, 0.5 * (-1) ** step)
        for beat in range(4):
            moment = when + beat * BEAT
            if (
                at["screen"] - 0.4 < moment < at["mark"] - 0.3
                and not at["whip"] < moment < at["proof"] - 0.1
            ):
                put(dry, moment, kick(), 0.34)
                put(dry, moment + BEAT / 2, hat(), 0.05, 0.3)

    put(wet, 0.05, rush(1.2, 0.4), 0.1)
    for moment, seconds in (
        (at["screen"], 0.9),
        (at["tunnel"], 1.0),
        (at["whip"], 1.0),
        (at["claim"], 0.9),
    ):
        put(wet, moment - seconds * 0.45, rush(seconds, 0.55), 0.2)
    put(wet, at["flash"] - 1.5, rush(1.65, 0.93), 0.24)
    for moment in (at["click"], at["sent"]):
        put(dry, moment, tap(0.05, 15, 0.3, 190))
    keys = np.arange(at["screen"] + 0.6, at["typed"], 0.052)
    for number, moment in enumerate(keys):
        put(
            dry,
            moment,
            tap(0.035, 13 + number % 5 * 2, 0.05 + number % 3 * 0.012, 260 + number % 7 * 25),
        )
    put(dry, at["proof"], stroke(), 1.5)
    put(wet, at["proof"] + 0.35, kick(38, 1.6), 0.5)
    for number, note in enumerate((15, 22, 27, 34)):
        put(wet, at["proof"] + 0.35 + number * 0.07, pluck(note + 12), 0.1)
        put(wet, at["flash"] + 0.05 + number * 0.06, pluck(note + 12), 0.09)
    put(wet, at["flash"] + 0.02, kick(36, 1.9), 0.62)

    # The room: an echo made of noise that dies away in two seconds.
    t = times(2.2)
    sound = dry.copy()
    for ear in (0, 1):
        room = soft(noise(t.size), 7) * np.exp(-t * 3.2)
        room /= np.sqrt((room**2).sum())
        length = size + t.size
        echo = np.fft.irfft(np.fft.rfft(wet[:, ear], length) * np.fft.rfft(room, length), length)
        sound[:, ear] += wet[:, ear] + 0.42 * echo[:size]
    fade = np.minimum(1, np.arange(size)[::-1] / (RATE * 0.9))
    sound = np.tanh(sound * 1.25) * fade[:, None]
    return sound / np.abs(sound).max() * 0.89


def main() -> None:
    at = json.loads((OUT / "launch-at.json").read_text())
    track = OUT / "launch.wav"
    with wave.open(str(track), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((music(at) * 32767).astype("<i2").tobytes())
    scenes = ["-f", "concat", "-safe", "0", "-i", OUT / "launch-pieces.txt"]
    sound = ["-i", track, "-c:a", "aac", "-b:a", "192k", "-shortest"]
    ffmpeg(*scenes, *sound, "-vf", COLOUR, *SMALL, "-crf", "17", OUT / "praman-launch.mp4")


if __name__ == "__main__":
    main()
