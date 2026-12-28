"""Procedural music and sound effects for Parallax Studio films."""
from __future__ import annotations

import math
import random
import wave
from array import array
from pathlib import Path

RATE = 22050
TAU = math.pi * 2

MOODS = {
    "bright": (112, 60, [0, 4, 7, 9], [0, 7, 9, 5]),
    "calm": (76, 57, [0, 4, 7, 11], [0, 5, 9, 7]),
    "tense": (96, 50, [0, 3, 7, 8], [0, 0, 8, 7]),
    "playful": (124, 62, [0, 4, 7, 12], [0, 5, 7, 5]),
    "epic": (90, 48, [0, 7, 12, 3], [0, 8, 3, 10]),
    "mysterious": (80, 52, [0, 3, 6, 10], [0, 1, 0, 6]),
    "warm": (88, 55, [0, 4, 7, 11], [0, 9, 5, 7]),
}
ENERGY = {"hook": 0.8, "setup": 0.6, "rising": 0.8, "mechanism": 0.7, "turn": 0.9, "payoff": 1.0, "ending": 0.6}


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _add(buf: array, start: float, samples: list[float], gain: float) -> None:
    i0 = int(start * RATE)
    for k, v in enumerate(samples):
        i = i0 + k
        if i >= len(buf):
            break
        if i >= 0:
            buf[i] += v * gain


def _tone(freq: float, dur: float, attack: float = 0.01, decay: float = 4.0, harm: float = 0.3) -> list[float]:
    n = int(dur * RATE)
    w = TAU * freq / RATE
    out = []
    for i in range(n):
        t = i / RATE
        env = min(1.0, t / attack) * math.exp(-decay * t) * min(1.0, (n - i) / (0.01 * RATE))
        out.append(env * (math.sin(w * i) + harm * math.sin(2 * w * i)))
    return out


def _sweep(f0: float, f1: float, dur: float, decay: float = 6.0) -> list[float]:
    n = int(dur * RATE)
    ph, out = 0.0, []
    for i in range(n):
        u = i / n
        ph += TAU * (f0 + (f1 - f0) * u) / RATE
        out.append(math.sin(ph) * math.exp(-decay * i / RATE) * min(1.0, i / 40))
    return out


def _noise(dur: float, rng: random.Random, smooth: float = 0.2, shape: str = "decay") -> list[float]:
    n = int(dur * RATE)
    y, out = 0.0, []
    for i in range(n):
        u = i / n
        y += smooth * (rng.uniform(-1, 1) - y)
        env = math.sin(math.pi * u) if shape == "swell" else (1 - u) ** 3
        out.append(y * env * 2)
    return out


def sfx_bank(seed: int) -> dict[str, list[float]]:
    r = random.Random(seed)
    chime = [a + b for a, b in zip(_tone(1320, 0.6, decay=5), _tone(1980, 0.6, decay=6))]
    return {
        "pop": _sweep(300, 900, 0.09, 25),
        "blip": _tone(880, 0.12, decay=20),
        "click": _noise(0.03, r, 0.8),
        "rise": _sweep(300, 1000, 0.4, 3),
        "fall": _sweep(900, 250, 0.4, 3),
        "whoosh": _noise(0.4, r, 0.12, "swell"),
        "thud": _sweep(140, 50, 0.2, 14),
        "boing": [math.sin(TAU * (220 + 80 * math.sin(i / RATE * 60)) * i / RATE) * math.exp(-8 * i / RATE) for i in range(int(0.35 * RATE))],
        "rattle": [v * (0.5 + 0.5 * math.sin(i / RATE * 120)) for i, v in enumerate(_noise(0.3, r, 0.5))],
        "crash": [a + b for a, b in zip(_noise(0.5, r, 0.6), _sweep(120, 40, 0.5, 6))],
        "chime": chime,
        "puff": _noise(0.35, r, 0.05, "swell"),
        "clap": _noise(0.08, r, 0.7),
        "step": _noise(0.06, r, 0.15),
    }


def render_soundtrack(film: dict, path: Path) -> Path | None:
    sound = film.get("sound") or {}
    if not sound.get("enabled", True):
        return None
    dur = float(film["duration"])
    buf = array("f", bytes(4 * int(dur * RATE)))
    mood = MOODS.get(sound.get("music", "none"))
    if mood:
        bpm, root, chord, prog = mood
        beat = 60 / bpm
        sections = sound.get("sections") or [{"t": 0, "role": "setup"}]
        cache: dict[tuple, list[float]] = {}

        def note(m: int, d: float, dec: float) -> list[float]:
            key = (m, d, dec)
            if key not in cache:
                cache[key] = _tone(_hz(m), d, attack=0.02, decay=dec, harm=0.2)
            return cache[key]

        step, t = 0, 0.0
        while t < dur:
            role = next((s["role"] for s in reversed(sections) if s["t"] <= t), "setup")
            e = ENERGY.get(role, 0.7)
            bar = (step // 8) % len(prog)
            base = root + prog[bar]
            if step % 8 == 0:
                _add(buf, t, note(base - 12, beat * 4, 1.2), 0.22 * e)
                for c in chord[:3]:
                    _add(buf, t, note(base + c, beat * 4, 0.9), 0.07 * e)
            if step % 2 == 0 or e > 0.85:
                m = base + 12 + chord[(step * 3 + bar) % len(chord)]
                _add(buf, t, note(m, beat, 5.0), 0.08 * e)
            step += 1
            t = step * beat / 2
    bank = sfx_bank(int(film.get("seed", 1)))
    for cue in sound.get("cues", []):
        s = bank.get(cue["sfx"])
        if s:
            _add(buf, cue["t"], s, 0.35 * float(cue.get("gain", 1)))
    fade = int(0.8 * RATE)
    n = len(buf)
    pcm = array("h", bytes(2 * n))
    for i in range(n):
        v = buf[i]
        if i > n - fade:
            v *= (n - i) / fade
        pcm[i] = int(max(-1.0, min(1.0, v)) * 32000)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return path
