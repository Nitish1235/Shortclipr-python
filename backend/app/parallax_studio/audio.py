"""Procedural music, ambience and sound effects for Parallax Studio films.

Each mood has its own instruments, rhythm and harmony. The film seed picks the
key, tempo, chord progression and melody, so every clip gets its own tune.
"""
from __future__ import annotations

import math
import random
import wave
from array import array
from pathlib import Path

RATE = 22050
TAU = math.pi * 2

MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]
DORIAN = [0, 2, 3, 5, 7, 9, 10]

# mood: bpm, root, scale, progressions (scale degrees), lead, pad, drums, arp
MOODS = {
    "bright": (112, 60, MAJOR, [[0, 4, 5, 3], [0, 3, 4, 3], [0, 5, 3, 4]], "pluck", "soft", "pop", "up"),
    "calm": (74, 57, MAJOR, [[0, 3, 5, 4], [0, 2, 3, 4], [3, 0, 4, 5]], "bell", "soft", "none", "sparse"),
    "tense": (100, 50, MINOR, [[0, 0, 5, 4], [0, 1, 0, 4], [0, 5, 6, 4]], "pluck", "dark", "pulse", "pulse"),
    "playful": (124, 62, MAJOR, [[0, 3, 4, 3], [0, 4, 0, 4], [0, 3, 0, 4]], "marimba", "none", "bounce", "bounce"),
    "epic": (92, 48, MINOR, [[0, 5, 2, 6], [0, 6, 5, 6], [0, 3, 5, 4]], "brass", "strings", "march", "up"),
    "mysterious": (80, 52, DORIAN, [[0, 1, 0, 4], [0, 3, 0, 6], [0, 4, 1, 0]], "bell", "dark", "none", "sparse"),
    "warm": (86, 55, MAJOR, [[0, 5, 3, 4], [0, 3, 0, 4], [3, 4, 2, 5]], "keys", "soft", "soft", "down"),
    "sad": (68, 52, MINOR, [[0, 5, 2, 6], [0, 3, 5, 4], [0, 6, 5, 4]], "keys", "strings", "none", "sparse"),
    "uplifting": (108, 58, MAJOR, [[0, 4, 5, 3], [3, 0, 4, 5], [5, 3, 0, 4]], "keys", "strings", "pop", "up"),
    "lofi": (78, 55, DORIAN, [[1, 4, 0, 5], [0, 3, 1, 4], [3, 2, 1, 0]], "keys", "soft", "lofi", "sparse"),
    "retro": (128, 60, MAJOR, [[0, 5, 3, 4], [0, 3, 4, 4], [5, 3, 0, 4]], "chip", "none", "chip", "up"),
    "funky": (104, 52, DORIAN, [[0, 3, 0, 3], [0, 0, 3, 4], [0, 6, 3, 0]], "pluck", "none", "funk", "bounce"),
    "cinematic": (84, 48, MINOR, [[0, 5, 2, 6], [0, 3, 0, 4], [5, 6, 0, 0]], "strings", "strings", "march", "pulse"),
    "corporate": (116, 60, MAJOR, [[0, 4, 5, 3], [0, 3, 5, 4], [3, 4, 0, 0]], "marimba", "soft", "four", "up"),
    "energetic": (136, 57, MINOR, [[0, 5, 2, 6], [0, 6, 5, 6], [5, 6, 0, 0]], "saw", "strings", "drive", "up"),
    "whimsical": (100, 64, MAJOR, [[0, 3, 1, 4], [0, 2, 3, 4], [0, 5, 1, 4]], "bell", "soft", "soft", "down"),
}
ENERGY = {"hook": 0.8, "setup": 0.55, "rising": 0.8, "mechanism": 0.65, "turn": 0.9, "payoff": 1.0, "ending": 0.55}

# instrument: harmonics, attack, decay
INSTR = {
    "pluck": ((1, 0.45, 0.2), 0.004, 7.0),
    "marimba": ((1, 0.0, 0.0, 0.25), 0.003, 9.0),
    "bell": ((1, 0.0, 0.35, 0.0, 0.15), 0.003, 2.6),
    "keys": ((1, 0.35, 0.12), 0.008, 3.2),
    "chip": ((1, 0.0, 0.33, 0.0, 0.2), 0.003, 4.0),
    "brass": ((1, 0.6, 0.4, 0.25), 0.05, 1.6),
    "strings": ((1, 0.5, 0.3, 0.15), 0.12, 0.8),
    "soft": ((1, 0.15), 0.15, 0.9),
    "dark": ((1, 0.4, 0.1), 0.2, 0.7),
    "bass": ((1, 0.3), 0.01, 2.2),
    "saw": ((1, 0.5, 0.33, 0.25, 0.2), 0.005, 5.5),
}


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _add(buf: array, start: float, samples: list[float], gain: float) -> None:
    i0 = max(0, int(start * RATE))
    n = min(len(samples), len(buf) - i0)
    for k in range(n):
        buf[i0 + k] += samples[k] * gain


def _tone(freq: float, dur: float, attack: float = 0.01, decay: float = 4.0, harm: float = 0.3) -> list[float]:
    return _voice(freq, dur, (1, harm), attack, decay)


def _voice(freq: float, dur: float, harms: tuple, attack: float, decay: float) -> list[float]:
    n = int(dur * RATE)
    # One cycle table keeps additive voices cheap.
    size = 512
    table = [sum(h * math.sin(TAU * (k + 1) * i / size) for k, h in enumerate(harms) if h and freq * (k + 1) < RATE / 2) for i in range(size)]
    norm = 1 / max(1e-6, max(abs(v) for v in table))
    step = freq * size / RATE
    att = max(1, int(attack * RATE))
    rel = int(0.012 * RATE)
    k_dec = math.exp(-decay / RATE)
    env_d, ph, out = 1.0, 0.0, [0.0] * n
    for i in range(n):
        env = env_d * (i / att if i < att else 1.0)
        if n - i < rel:
            env *= (n - i) / rel
        out[i] = table[int(ph) & 511] * env * norm
        ph += step
        env_d *= k_dec
    return out


def _sweep(f0: float, f1: float, dur: float, decay: float = 6.0) -> list[float]:
    n = int(dur * RATE)
    ph, out = 0.0, []
    for i in range(n):
        u = i / n
        ph += TAU * (f0 + (f1 - f0) * u) / RATE
        out.append(math.sin(ph) * math.exp(-decay * i / RATE) * min(1.0, i / 40, (n - i) / 80))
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


def _mix(*parts: list[float]) -> list[float]:
    n = max(len(p) for p in parts)
    return [sum(p[i] for p in parts if i < len(p)) for i in range(n)]


def _seq(notes: list[tuple[float, list[float]]]) -> list[float]:
    n = max(int(t * RATE) + len(s) for t, s in notes)
    out = [0.0] * n
    for t, s in notes:
        i0 = int(t * RATE)
        for i, v in enumerate(s):
            out[i0 + i] += v
    return out


def sfx_bank(seed: int, key: int = 72) -> dict[str, list[float]]:
    r = random.Random(seed)
    p = r.uniform(0.9, 1.12)
    k = _hz(key)
    return {
        "pop": _sweep(300 * p, 900 * p, 0.09, 25),
        "blip": _tone(k, 0.12, decay=20),
        "click": _noise(0.03, r, 0.8),
        "rise": _sweep(300 * p, 1000 * p, 0.4, 3),
        "fall": _sweep(900 * p, 250 * p, 0.4, 3),
        "whoosh": _noise(0.4, r, 0.12, "swell"),
        "thud": _sweep(140 * p, 50, 0.2, 14),
        "boing": [math.sin(TAU * (220 * p + 80 * math.sin(i / RATE * 60)) * i / RATE) * math.exp(-8 * i / RATE) for i in range(int(0.35 * RATE))],
        "rattle": [v * (0.5 + 0.5 * math.sin(i / RATE * 120)) for i, v in enumerate(_noise(0.3, r, 0.5))],
        "crash": _mix(_noise(0.5, r, 0.6), _sweep(120, 40, 0.5, 6)),
        "chime": _mix(_voice(k * 2, 0.7, INSTR["bell"][0], 0.003, 5), _voice(k * 3, 0.7, (1,), 0.003, 6)),
        "puff": _noise(0.35, r, 0.05, "swell"),
        "clap": _seq([(0, _noise(0.05, r, 0.7)), (0.012, _noise(0.08, r, 0.6))]),
        "step": _noise(0.06, r, 0.15),
        "step_hard": _mix(_noise(0.04, r, 0.5), _sweep(180, 90, 0.05, 40)),
        "step_soft": _noise(0.08, r, 0.08),
        "coin": _seq([(0, _voice(k * 2, 0.08, INSTR["chip"][0], 0.002, 8)), (0.07, _voice(k * 2.5, 0.35, INSTR["chip"][0], 0.002, 8))]),
        "paper": _noise(0.18, r, 0.7, "swell"),
        "glass": _mix(_voice(2400 * p, 0.3, (1, 0, 0.3), 0.002, 12), _voice(3100 * p, 0.2, (1,), 0.002, 14)),
        "metal": _mix(_voice(620 * p, 0.4, (1, 0, 0.5, 0, 0.3), 0.002, 9), _voice(930 * p, 0.3, (1,), 0.002, 10)),
        "wood": _mix(_sweep(260 * p, 180, 0.1, 30), _noise(0.04, r, 0.3)),
        "splash": _mix(_noise(0.35, r, 0.35), _sweep(500, 1200, 0.12, 20)),
        "zap": [math.copysign(0.6, math.sin(TAU * (900 - 700 * i / (0.25 * RATE)) * i / RATE)) * math.exp(-9 * i / RATE) for i in range(int(0.25 * RATE))],
        "engine": [math.sin(TAU * (70 + 40 * i / (0.6 * RATE)) * i / RATE) * 0.7 * math.sin(math.pi * i / (0.6 * RATE)) + r.uniform(-0.1, 0.1) for i in range(int(0.6 * RATE))],
        "door": _seq([(0, _sweep(200, 120, 0.12, 20)), (0.1, _noise(0.05, r, 0.6))]),
        "beep": _seq([(0, _tone(k * 1.5, 0.07, decay=15)), (0.1, _tone(k * 2, 0.09, decay=15))]),
        "strum": _seq([(i * 0.03, _voice(k * m, 0.6, INSTR["pluck"][0], 0.004, 5)) for i, m in enumerate((0.5, 0.75, 1.0))]),
        "chirp": _seq([(0, _sweep(2200, 3200, 0.07, 15)), (0.1, _sweep(2400, 3400, 0.07, 15))]),
        "crackle": [r.uniform(-1, 1) * (1 if r.random() < 0.02 else 0.05) * (1 - i / (0.4 * RATE)) for i in range(int(0.4 * RATE))],
        "question": _seq([(0, _tone(k, 0.1, decay=14)), (0.1, _sweep(k, k * 1.5, 0.18, 8))]),
        "alert": _seq([(0, _tone(k * 1.5, 0.08, decay=12)), (0.1, _tone(k * 1.5, 0.12, decay=12))]),
        "idea": _seq([(i * 0.06, _voice(k * m, 0.4, INSTR["bell"][0], 0.003, 7)) for i, m in enumerate((1, 1.25, 1.5))]),
        "heart": _seq([(0, _sweep(110, 70, 0.12, 18)), (0.18, _sweep(100, 60, 0.12, 18))]),
        "drip": _sweep(600 * p, 1400 * p, 0.1, 20),
        "party": _mix(_noise(0.25, r, 0.5), _seq([(i * 0.05, _voice(k * m, 0.3, INSTR["bell"][0], 0.003, 9)) for i, m in enumerate((1, 1.25, 1.5, 2))])),
        "slide_up": _sweep(400 * p, 1200 * p, 0.25, 4),
        "gulp": _sweep(500, 200, 0.15, 12),
        "tick": _seq([(i * 0.06, _tone(k * (2 + 0.25 * i), 0.05, decay=45)) for i in range(5)]),
        "shimmer": _mix(_sweep(k, k * 2, 0.35, 5), _voice(k * 1.5, 0.5, INSTR["bell"][0], 0.02, 5)),
        "swish": _mix(_noise(0.16, r, 0.25, "swell"), _sweep(160, 60, 0.12, 18)),
        "tap": _mix(_noise(0.03, r, 0.4), _tone(k / 2, 0.06, decay=30)),
    }


# Which sound a prop makes when it is handled or used.
MATERIAL = {
    "coin": "coin", "money": "coin", "key": "metal", "sword": "metal", "shield": "metal", "trophy": "metal", "medal": "metal",
    "gear": "metal", "lock": "metal", "hammer": "metal", "wrench": "metal", "anchor": "metal", "magnet": "metal", "crown": "metal",
    "book": "paper", "letter": "paper", "map": "paper", "document": "paper", "ticket": "paper", "pencil": "paper",
    "cup": "glass", "bottle": "glass", "flask": "glass", "glasses": "glass", "hourglass": "glass",
    "box": "wood", "crate": "wood", "barrel": "wood", "chair": "wood", "table": "wood", "desk": "wood", "basket": "wood", "chest": "wood",
    "water_drop": "splash", "fish": "splash", "boat": "splash",
    "lightning": "zap", "battery": "zap", "atom": "zap", "lightbulb": "idea",
    "phone": "beep", "laptop": "beep", "computer": "beep", "screen": "beep", "tv": "beep", "camera": "click",
    "game_controller": "beep", "robot_toy": "beep", "robot_arm": "zap", "satellite": "beep", "speaker": "strum", "headphones": "strum",
    "guitar": "strum", "microphone": "tap", "car": "engine", "bus": "engine", "train": "engine", "rocket": "engine", "plane": "engine",
    "door": "door", "bird": "chirp", "fire": "crackle", "candle": "crackle", "volcano": "crackle", "ball": "boing",
    "heart": "heart", "star": "chime", "question": "question", "check": "idea", "clock": "tap", "dumbbell": "thud", "rock": "thud",
}


def material_sound(kind: str | None, default: str | None) -> str | None:
    return MATERIAL.get(kind or "", default)


AMBIENCE = {
    "beach": "waves", "underwater": "water", "forest": "birds", "jungle": "birds", "meadow": "birds", "village": "birds",
    "city": "city", "factory": "hum", "lab": "hum", "office": "room", "hospital": "hum", "space": "space",
    "cave": "drips", "mountains": "wind", "snow": "wind", "desert": "wind", "cafe": "room", "shop": "room",
    "farm": "birds", "harbor": "waves", "gym": "room", "library": "room",
}
WEATHER_AMB = {"rain": "rain", "wind": "wind", "snow": "wind", "embers": "fire", "bubbles": "water", "fireflies": "night"}


def _ambience(kind: str, dur: float, r: random.Random) -> list[float]:
    n = int(dur * RATE)
    out = [0.0] * n
    y = 0.0
    sm = {"waves": 0.04, "water": 0.02, "city": 0.03, "rain": 0.5, "wind": 0.03, "room": 0.02, "fire": 0.1}.get(kind, 0.02)
    for i in range(n):
        t = i / RATE
        y += sm * (r.uniform(-1, 1) - y)
        if kind == "waves":
            v = y * (0.4 + 0.6 * (0.5 + 0.5 * math.sin(t * 0.9)))
        elif kind == "wind":
            v = y * (0.5 + 0.5 * math.sin(t * 0.5))
        elif kind == "hum":
            v = 0.08 * math.sin(TAU * 110 * t) + 0.04 * math.sin(TAU * 220 * t)
        elif kind == "space":
            v = 0.12 * math.sin(TAU * 55 * t) * (0.6 + 0.4 * math.sin(t * 0.7))
        elif kind == "rain":
            v = y * 0.25
        elif kind == "night":
            v = 0.04 * math.sin(TAU * 4200 * t) * (1 if (t * 3) % 1 < 0.3 else 0)
        elif kind == "fire":
            v = y * 0.5 + (r.uniform(-0.6, 0.6) if r.random() < 0.0008 else 0)
        else:
            v = y * 0.6
        out[i] = v
    if kind in ("birds", "drips"):
        t = r.uniform(0.2, 1.0)
        while t < dur - 0.3:
            s = _sweep(2400, 3300, 0.08, 14) if kind == "birds" else _sweep(900, 1500, 0.1, 18)
            i0 = int(t * RATE)
            for k, v in enumerate(s):
                if i0 + k < n:
                    out[i0 + k] += v * 0.15
            t += r.uniform(0.8, 2.2)
    fade = min(n // 2, int(0.4 * RATE))
    for i in range(fade):
        out[i] *= i / fade
        out[n - 1 - i] *= i / fade
    return out


def _drums(r: random.Random) -> dict[str, list[float]]:
    return {
        "kick": _sweep(120, 45, 0.18, 16),
        "snare": _mix(_noise(0.12, r, 0.6), _sweep(220, 160, 0.08, 25)),
        "hat": _noise(0.03, r, 0.95),
        "tom": _sweep(160, 90, 0.25, 10),
    }


# Eight steps per bar.
PATTERNS = {
    "pop": {"kick": [0, 4], "snare": [2, 6], "hat": [1, 3, 5, 7]},
    "four": {"kick": [0, 2, 4, 6], "hat": [1, 3, 5, 7], "snare": [2, 6]},
    "bounce": {"kick": [0, 3, 4], "snare": [2, 6], "hat": [1, 5]},
    "pulse": {"kick": [0, 2, 4, 6], "hat": [0, 1, 2, 3, 4, 5, 6, 7]},
    "march": {"tom": [0, 3, 4, 6], "kick": [0, 4]},
    "soft": {"kick": [0, 4], "hat": [2, 6]},
    "lofi": {"kick": [0, 3], "snare": [2, 6], "hat": [1, 3, 5, 7]},
    "chip": {"kick": [0, 4], "snare": [2, 6], "hat": [0, 2, 4, 6]},
    "drive": {"kick": [0, 2, 3, 4, 6], "snare": [2, 6], "hat": [0, 1, 2, 3, 4, 5, 6, 7]},
    "funk": {"kick": [0, 3, 5], "snare": [2, 6], "hat": [0, 1, 2, 3, 4, 5, 6, 7]},
}


def _degree(root: int, scale: list[int], d: int) -> int:
    return root + 12 * (d // len(scale)) + scale[d % len(scale)]


class Tune:
    def __init__(self, mood: str, rng: random.Random):
        bpm, root, scale, progs, lead, pad, drums, arp = MOODS[mood]
        self.mood = mood
        self.beat = 60 / (bpm * rng.uniform(0.94, 1.06))
        self.root = root + rng.choice([-2, -1, 0, 1, 2, 3])
        self.scale, self.prog = scale, rng.choice(progs)
        self.lead, self.pad, self.drums, self.arp = lead, pad, drums, arp
        # A two-bar melody motif, reused with small changes.
        rhythm = rng.choice([[0, 2, 3, 4, 6], [0, 1, 2, 4, 6, 7], [0, 3, 4, 6], [0, 2, 4, 5, 6], [1, 2, 4, 6]])
        self.motif, d = [], rng.choice([0, 2, 4])
        for s in rhythm:
            d = max(-1, min(8, d + rng.choice([-2, -1, -1, 1, 1, 2])))
            self.motif.append((s, d))
        self.swing = 0.12 if drums in ("lofi", "funk") else 0.0


def render_music(buf: array, sound: dict, dur: float, rng: random.Random, cache: dict) -> int:
    mood = sound.get("music", "none")
    if mood not in MOODS:
        return 72
    sections = sound.get("sections") or [{"t": 0, "role": "setup"}]
    first = Tune(mood, rng)
    shift = sound.get("shift")
    second = Tune(shift, rng) if shift in MOODS and shift != mood else None
    montage = bool(sound.get("montage"))
    if montage:
        # Montage cuts sit on this grid, so both tunes keep the nominal tempo.
        first.beat = 60 / MOODS[mood][0]
        if second:
            second.beat = first.beat
    shift_at = next((s["t"] for s in sections if s["role"] in ("turn", "payoff")), None) if second else None
    kit = _drums(rng)

    def note(inst: str, m: int, d: float) -> list[float]:
        key = (inst, m, round(d, 2))
        if key not in cache:
            h, a, dec = INSTR[inst]
            cache[key] = _voice(_hz(m), key[2], h, a, dec)
        return cache[key]

    tune, step, t = first, 0, 0.0
    while t < dur:
        if second and shift_at is not None and tune is first and t >= shift_at and step % 8 == 0:
            tune, step = second, 0
        role = next((s["role"] for s in reversed(sections) if s["t"] <= t), "setup")
        e = ENERGY.get(role, 0.7)
        if montage or tune.mood == "energetic":
            e = 0.72 + 0.28 * e
        bar, s8 = step // 8, step % 8
        deg = tune.prog[bar % len(tune.prog)]
        chord = [_degree(tune.root, tune.scale, deg + i) for i in (0, 2, 4, 6)]
        eighth = tune.beat / 2
        at = t + (tune.swing * eighth if s8 % 2 else 0)
        if s8 == 0:
            _add(buf, at, note("bass", chord[0] - 12, tune.beat * (2 if tune.drums in ("funk", "pop", "four", "drive") else 4)), 0.2 * e)
            if tune.pad != "none":
                for c in chord[:3 if tune.mood != "lofi" else 4]:
                    _add(buf, at, note(tune.pad, c, tune.beat * 4), 0.05 * e)
        if s8 == 4 and tune.drums in ("funk", "pop", "four", "bounce", "drive"):
            _add(buf, at, note("bass", chord[2] - 12, tune.beat * 2), 0.14 * e)
        if tune.drums == "drive" and s8 in (3, 7):
            _add(buf, at, note("bass", chord[0] - 12, tune.beat), 0.1 * e)
        # Accompaniment pattern.
        arp = tune.arp
        play = {"up": s8 % 2 == 0 or e > 0.85, "down": s8 % 2 == 0, "bounce": s8 % 2 == 1, "pulse": True, "sparse": s8 in (0, 3, 6)}[arp]
        if play:
            idx = {"up": s8 % 4, "down": 3 - s8 % 4, "bounce": (s8 // 2) % 3, "pulse": 0, "sparse": s8 % 3}[arp]
            _add(buf, at, note(tune.lead if arp != "pulse" else "pluck", chord[idx], tune.beat), 0.045 * e)
        # Melody comes in after the opening bar and rests on calm sections.
        if (bar >= 1 or dur < 12) and e >= 0.6 and bar % 4 != 3:
            for ms, md in tune.motif:
                if ms == s8:
                    m = _degree(tune.root + 12, tune.scale, md + (deg % 3 if bar % 2 else 0))
                    _add(buf, at, note(tune.lead, m, tune.beat * 1.2), 0.06 * e)
        if tune.drums != "none" and e >= 0.6:
            for name, hits in PATTERNS[tune.drums].items():
                if s8 in hits and (e >= 0.75 or name in ("kick", "hat")):
                    _add(buf, at, kit[name], {"kick": 0.16, "snare": 0.06, "hat": 0.035, "tom": 0.12}[name] * e)
        step += 1
        t += eighth

    # Short musical stingers on the turn and the payoff.
    for sec in sections:
        if sec["role"] in ("turn", "payoff") and 0.5 < sec["t"] < dur - 1:
            tn = second if second and shift_at is not None and sec["t"] >= shift_at else first
            base = tn.root + 12
            seq = [0, 2, 4, 7] if sec["role"] == "payoff" else [4, 1, 0]
            for i, d in enumerate(seq):
                _add(buf, sec["t"] + i * 0.07, note("bell" if sec["role"] == "payoff" else "brass", _degree(base, tn.scale, d), 0.6), 0.05)
    return first.root + 12


def render_soundtrack(film: dict, path: Path) -> Path | None:
    sound = film.get("sound") or {}
    if not sound.get("enabled", True):
        return None
    dur = float(film["duration"])
    seed = int(film.get("seed", 1))
    rng = random.Random(seed ^ 0xA0D10)
    buf = array("f", bytes(4 * int(dur * RATE)))
    key = render_music(buf, sound, dur, rng, {})
    for i in range(len(buf)):
        buf[i] *= 1.35

    # Ambience follows each run of shots in the same set.
    sets = {s["id"]: s for s in film.get("sets", [])}
    shots = film.get("shots") or []
    i = 0
    while i < len(shots):
        j = i
        while j + 1 < len(shots) and shots[j + 1]["set"] == shots[i]["set"]:
            j += 1
        st = sets.get(shots[i]["set"], {})
        kind = WEATHER_AMB.get(st.get("weather")) or AMBIENCE.get(st.get("kind"))
        if kind == "birds" and st.get("time") == "night":
            kind = "night"
        span = shots[j]["end"] - shots[i]["start"]
        if kind and span > 0.5:
            _add(buf, shots[i]["start"], _ambience(kind, span, rng), 0.12)
        i = j + 1

    bank = sfx_bank(seed, key)
    for cue in sound.get("cues", []):
        s = bank.get(cue["sfx"])
        if s:
            _add(buf, cue["t"], s, 0.35 * float(cue.get("gain", 1)))
    fade = int(0.8 * RATE)
    n = len(buf)
    peak = max((abs(v) for v in buf), default=0)
    norm = 0.95 / peak if peak > 0.95 else 1.0
    pcm = array("h", bytes(2 * n))
    for i in range(n):
        v = buf[i] * norm
        if i > n - fade:
            v *= (n - i) / fade
        pcm[i] = int(max(-1.0, min(1.0, v)) * 32000)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return path
