"""Film compiler: turns the story and choreography into a renderable timeline.

The compiler owns everything the model should not: real timing from word
timestamps, layout, world-state continuity, camera framing, captions and sound
cues. It is deterministic for a given input and seed.
"""
from __future__ import annotations

import hashlib
import random
import re
from typing import Any

from . import ENGINE, VOCAB
from .audio import material_sound
from .rules import RuleBook, reaction_to, separate_colors, stagger
from .picture import (
    ROLE_POSES,
    ROLE_PROPS,
    frozen_prop_issues,
    grounding_issues,
    identity_issues,
    named,
    occlusion_issues,
    repeated_pictures,
    same_camera,
    shot_rhythm_issues,
    technique_issues,
    verbs_in,
    visual_balance_issues,
)
from .schema import covers_change, norm_word, tokenize

SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
FPS = 30
CHAR_H = 400
DEPTH = {"front": (80, 1.08), "middle": (0, 1.0), "back": (-95, 0.8)}
IRIS = ["#5a3a22", "#3a6a9a", "#4a7a4a", "#2a2020", "#7a5a2a", "#6a4a7a"]
SEATED = ("sit", "sit_floor", "kneel", "crouch")
FLOATING = {"sun", "moon", "cloud", "planet", "satellite", "plane", "bird", "fish", "submarine", "jellyfish", "question", "lightbulb", "heart", "star", "atom", "dna", "cell", "virus", "lightning", "arrow", "check", "eye", "brain"}
SURFACES = ("table", "desk", "counter", "shelf", "bench")
TABLETOP = {"laptop", "computer", "phone", "cup", "book", "bottle", "flask", "lamp", "microscope", "camera", "document", "letter", "ticket", "clock", "cake", "pizza", "apple", "trophy", "candle", "screen", "tv", "pill", "key", "money", "coin"}
SFX = {
    "appear": "pop", "disappear": "pop", "grow": "rise", "shrink": "fall", "spin": "whoosh", "shake": "rattle",
    "bounce": "boing", "float": "rise", "fall": "thud", "glow": "chime", "activate": "click", "deactivate": "click",
    "break": "crash", "fill": "rise", "pulse": "blip", "wobble": "boing", "move": "whoosh",
    "pick_up": "pop", "put_down": "thud", "give": "pop", "throw": "whoosh", "use": "click", "sit_on": "thud",
    "ride": "whoosh", "inspect": "question", "strike": "thud", "eat": "tap", "lift": "rise", "workout": "tap", "hug": "heart",
    "jump": "boing", "clap": "clap", "cheer": "party", "surprised": "alert", "scared": "gulp", "think": "question",
    "facepalm": "tap", "phone": "beep", "work": "tap", "push": "thud", "pull": "rise", "dance": "strum", "hands_up": "slide_up",
    "sparkle": "chime", "burst": "pop", "smoke": "puff", "rings": "blip", "flow": "rise", "connect": "blip",
    "highlight": "blip", "confetti": "party", "question": "question", "exclaim": "alert", "hearts": "heart",
    "idea": "idea", "impact": "crash", "speed": "whoosh", "spotlight": "click", "sweat": "drip", "zzz": "puff",
}


PROP_ZOOM = {"full": (1.08, 1.35), "medium": (1.35, 1.75), "close": (1.7, 2.2), "insert": (2.1, 2.6)}
NEXT_SIZE = {"wide": "medium", "full": "medium", "medium": "close", "close": "full", "insert": "medium"}


def seed_for(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


def world_for(aspect: str) -> dict:
    w, h = SIZES[aspect]
    half = {"9:16": 330, "1:1": 480, "16:9": 720}[aspect]
    base = w / (2 * half)
    anchor = h * {"9:16": 0.68, "1:1": 0.72, "16:9": 0.74}[aspect]
    return {"halfWidth": half, "base": round(base, 4), "anchorY": round(anchor, 1), "panRange": round(half * 0.9), "tiltRange": 420}


def align_words(beats: list[dict], timestamps: list[dict], duration: float, audio_seconds: float | None = None) -> tuple[list[list[dict]], float]:
    """Attach real start and end times to every script word.

    Returns per-beat word lists and the tempo factor needed to fit the narration.
    """
    tokens = [(bi, tok) for bi, b in enumerate(beats) for tok in tokenize(b["narration"])]
    ts, owner = [], []
    for t in timestamps or []:
        try:
            s, e = float(t["start"]), float(t["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if e >= s:
            ts.append((norm_word(str(t.get("word", ""))), s, e))
            b = t.get("beat_index")
            owner.append(b if isinstance(b, int) and not isinstance(b, bool) and 0 <= b < len(beats) else None)
    # The voice engine tags each word with its beat; grouped segments tag them only roughly.
    tagged = len(beats) > 1 and all(b is not None for b in owner) and len(set(owner)) >= len(beats) * 0.8
    n = len(tokens)
    times: list[tuple[float, float] | None] = [None] * n
    if ts:
        if len(ts) == n:
            times = [(s, e) for _, s, e in ts]
        else:
            j = 0
            for i, (bi, tok) in enumerate(tokens):
                key = norm_word(tok)
                if tagged:
                    while j < len(ts) and owner[j] < bi - 1:
                        j += 1
                for k in range(j, min(len(ts), j + 6)):
                    if tagged and owner[k] > bi + 1:
                        break
                    if ts[k][0] == key and key:
                        times[i] = (ts[k][1], ts[k][2])
                        j = k + 1
                        break
            matched = sum(t is not None for t in times)
            if matched < n * 0.5 and tagged:
                times = []
                by_beat: dict[int, list] = {}
                for b, item in zip(owner, ts):
                    by_beat.setdefault(b, []).append(item)
                for bi, beat in enumerate(beats):
                    count = len(tokenize(beat["narration"]))
                    span = by_beat.get(bi)
                    for m in range(count):
                        if not span:
                            times.append(None)
                            continue
                        a = span[min(len(span) - 1, int(m * len(span) / count))]
                        z = span[min(len(span) - 1, max(int(m * len(span) / count), int((m + 1) * len(span) / count) - 1))]
                        times.append((a[1], max(a[2], z[2])))
                last_t = ts[0][1]
                for i, x in enumerate(times):
                    if x is None or x[1] < last_t:
                        x = times[i] = (last_t, last_t + 0.08)
                    last_t = x[1]
            elif matched < n * 0.5:
                times = []
                for i in range(n):
                    a = ts[min(len(ts) - 1, int(i * len(ts) / n))]
                    b = ts[min(len(ts) - 1, max(int(i * len(ts) / n), int((i + 1) * len(ts) / n) - 1))]
                    times.append((a[1], max(a[2], b[2])))
            else:
                end = ts[-1][2]
                i = 0
                while i < n:
                    if times[i] is None:
                        k = i
                        while k < n and times[k] is None:
                            k += 1
                        lo = times[i - 1][1] if i else ts[0][1]
                        hi = times[k][0] if k < n else end
                        hi = max(hi, lo + 0.05 * (k - i))
                        step = (hi - lo) / (k - i)
                        for m in range(i, k):
                            times[m] = (lo + step * (m - i), lo + step * (m - i + 1))
                        i = k
                    else:
                        i += 1
    else:
        span = audio_seconds if audio_seconds and audio_seconds > 1 else duration * 0.94
        weights = [max(2, len(tok)) + 1.5 for _, tok in tokens]
        total, cur = sum(weights), 0.0
        times = []
        for wgt in weights:
            d = span * wgt / total
            times.append((cur, cur + d * 0.92))
            cur += d

    last = times[-1][1] if times else 0
    limit = duration - 0.4
    tempo = 1.0
    if last > limit:
        tempo = min(1.35, last / limit)
    out: list[list[dict]] = [[] for _ in beats]
    prev = 0.0
    for (bi, tok), (s, e) in zip(tokens, times):
        s = max(prev, s / tempo)
        e = max(s + 0.04, e / tempo)
        s, e = min(s, duration - 0.1), min(e, duration - 0.05)
        prev = s
        out[bi].append({"w": tok, "s": round(s, 3), "e": round(e, 3)})
    return out, round(tempo, 4)


def beat_spans(words: list[list[dict]], duration: float) -> list[tuple[float, float]]:
    cuts = [min((words[i - 1][-1]["e"] + words[i][0]["s"]) / 2, words[i][0]["s"]) for i in range(1, len(words))]
    n = len(words)
    starts = [0.0]
    if n and duration < 0.6 * n:
        # Too many beats for the usual spacing: follow the words with a shorter minimum.
        least = min(0.4, duration / n * 0.5)
        for i, cut in enumerate(cuts, 1):
            starts.append(max(starts[-1] + least, min(cut, duration - least * (n - i))))
    else:
        for cut in cuts:
            starts.append(max(starts[-1] + 0.5, cut))
        # Keep every beat at least a little long if the narration ran out of room.
        for i in range(len(starts) - 1, 0, -1):
            starts[i] = min(starts[i], (starts[i + 1] if i + 1 < len(starts) else duration) - 0.4)
    return [(round(starts[i], 3), round(starts[i + 1] if i + 1 < len(starts) else duration, 3)) for i in range(len(starts))]


FACE_BASE = {
    "round": (1.04, 0.98, 0.72, 1.1, 0.7),
    "oval": (0.94, 1.08, 0.62, 1.0, 0.6),
    "square": (1.02, 1.02, 0.95, 0.95, 0.85),
    "heart": (1.02, 1.02, 0.42, 1.08, 0.25),
    "long": (0.86, 1.16, 0.66, 0.92, 0.55),
}
EYE_SHAPES = {"round": ["round", "wide_oval"], "almond": ["almond", "narrow"], "dot": ["minimal_dot"], "wide": ["wide_oval", "round"]}
NOSES = ["button", "wide_round", "straight_bridge", "hooked", "minimal_shadow", "sharp_anime"]
HAIR_VARIANTS = {"short": ["short_messy", "swept", "pompadour"], "bun": ["bun", "bun_bangs"], "long": ["long_straight", "long_wavy"]}


def _jitter(hex_: str, rng: random.Random, amt: int = 14) -> str:
    v = [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{max(0, min(255, c + rng.randint(-amt, amt))):02x}" for c in v)


def build_face(m: dict, rng: random.Random, used: set) -> dict:
    """A fresh parametric face for this film; cast members never share an eye and nose pairing."""
    hw, hh, jaw, cheek, chin = FACE_BASE.get(m["face_shape"], FACE_BASE["round"])
    child = m["age"] == "child"
    elder = m["age"] == "elder"
    eyes = EYE_SHAPES.get(m["eyes"], ["round"])
    noses = ["button", "wide_round", "minimal_shadow"] if child else NOSES
    pairs = [(e, n) for e in eyes for n in noses]
    eye, nose = rng.choice([p for p in pairs if p not in used] or pairs)
    used.add((eye, nose))
    u = lambda lo, hi: round(rng.uniform(lo, hi), 3)
    dna = {
        "headWidth": round(hw * rng.uniform(0.9, 1.1), 3),
        "headHeight": round(hh * rng.uniform(0.92, 1.08), 3),
        "jawWidth": round(jaw * rng.uniform(0.8, 1.15) * (0.9 if child else 1), 3),
        "cheekFullness": round(cheek * rng.uniform(0.9, 1.1) * (1.06 if child else 1), 3),
        "chinRoundness": round(max(0.0, min(1.0, chin + rng.uniform(-0.25, 0.25))), 3),
        "eyeShape": eye,
        "eyeScaleX": u(0.8, 1.2) * (1.08 if child else 1),
        "eyeScaleY": u(0.78, 1.2) * (1.1 if child else 1),
        "eyeTilt": u(-0.14, 0.14),
        "eyeSpacing": u(0.84, 1.18),
        "noseShape": nose,
        "browWeight": u(0.55, 1.7) * (0.75 if child else 1),
        "mouthWidth": u(0.78, 1.22),
        "earScale": u(0.8, 1.25),
        "wrinkles": u(0.45, 0.9) if elder else (u(0.1, 0.3) if m["age"] == "adult" and rng.random() < 0.2 else 0),
        "freckles": rng.random() < (0.3 if child else 0.15),
        "mole": rng.random() < 0.12,
        "earrings": m["age"] in ("adult", "teen") and rng.random() < 0.18,
        "glasses": rng.choice(["round", "square"]) if m["accessory"] == "glasses" or (elder and rng.random() < 0.3) else "none",
        "beard": "none",
        "mustache": "none",
    }
    if m["accessory"] == "beard":
        dna["beard"] = rng.choice(["full", "goatee", "stubble"])
        dna["mustache"] = rng.choice(["none", "thin", "walrus", "handlebar"])
    elif m["age"] in ("adult", "elder") and m["hair_style"] in ("short", "bald", "spiky", "curly", "afro") and rng.random() < 0.3:
        if rng.random() < 0.5:
            dna["beard"] = rng.choice(["stubble", "goatee", "full"])
        else:
            dna["mustache"] = rng.choice(["thin", "walrus", "handlebar"])
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in dna.items()}


def build_cast(story: dict, rng: random.Random) -> list[dict]:
    out = []
    used: set = set()
    for m in story["cast"]:
        scale = {"child": 0.8, "teen": 0.93, "adult": 1.0, "elder": 0.96}[m["age"]] if m["kind"] == "human" else 1.0
        if m["kind"] == "animal" and m["species"] in ("mouse", "bird"):
            scale = 0.8
        hair_style = m["hair_style"]
        if hair_style in HAIR_VARIANTS:
            hair_style = rng.choice(HAIR_VARIANTS[hair_style])
        out.append({
            "id": m["id"], "name": m["name"], "kind": m["kind"], "species": m["species"], "age": m["age"], "build": m["build"],
            "skin": _jitter(m["skin"], rng, 8), "hair": _jitter(m["hair"], rng, 12), "hairStyle": hair_style, "outfit": m["outfit"],
            "shirt": m["shirt"], "pants": m["pants"], "accent": m["accent"], "accessory": m["accessory"],
            "faceShape": m["face_shape"], "eyes": m["eyes"],
            "shoes": rng.choice(["#2a2030", "#5a3a2a", "#f0f0f0", "#c44a3a", "#3a5a8a", "#6a8a4a"]),
            "iris": rng.choice(IRIS),
            "phase": round(rng.uniform(0, 6.28), 3),
            "scale": round(scale * rng.uniform(0.95, 1.05), 3),
            "variant": rng.randrange(4),
            "emblem": rng.randrange(4),
            "metal": rng.choice(["#c8d0dc", "#d8cbb8", "#b8d0c8", "#d0c0d8"]),
            "dna": build_face(m, rng, used),
            "face": {
                "eyeGap": round(rng.uniform(0.28, 0.42), 3),
                "eyeSize": round(rng.uniform(0.13, 0.21), 3),
                "brow": round(rng.uniform(0.04, 0.11), 3),
                "nose": round(rng.random(), 3),
                "mouth": round(rng.uniform(0.14, 0.28), 3),
                "part": round(rng.uniform(-0.8, 0.8), 3),
            },
        })
    return out


def build_sticks(story: dict, cast: list[dict], rng: random.Random) -> None:
    """Give each stick figure its own proportions and details for this film."""
    style = story.get("stick_style") or rng.choice(list(VOCAB["stick_styles"]))
    used_eyes: list[str] = []
    for c in cast:
        u = lambda lo, hi: round(rng.uniform(lo, hi), 3)
        eyes = [e for e in ("dot", "oval", "white", "sleepy", "lash", "big") if e not in used_eyes] or ["dot"]
        eye = {"dot": "dot", "wide": "big", "almond": rng.choice(["sleepy", "lash"])}.get(c["eyes"]) or rng.choice(eyes)
        if eye in used_eyes:
            eye = rng.choice(eyes)
        used_eyes.append(eye)
        c["stick"] = {
            "style": style,
            "head": u(0.88, 1.14),
            "torso": u(0.88, 1.12),
            "width": u(0.85, 1.2),
            "limb": u(0.85, 1.2),
            "arm": u(0.92, 1.1),
            "eye": eye,
            "eyeY": u(-4, 8),
            "brow": rng.choice(["line", "arch", "thick", "none"]),
            "nose": rng.choice(["none", "none", "dot", "line", "round"]),
            "pattern": rng.choice(["plain", "stripe", "buttons", "tie", "collar", "pocket", "badge", "belt", "dots"]),
            "fringe": rng.randrange(4),
            "volume": u(0.8, 1.25),
            "hands": rng.choice(["mitt", "mitt", "dot"]),
            "feet": rng.choice(["line", "shoe"]),
            "tint": rng.choice(["#fffdf8", "#fffdf8", "#fff8ee", "#fbfbff"]),
            "blush": rng.random() < 0.3,
            "wobble": u(0, 6.28),
        }


def build_props(story: dict) -> list[dict]:
    out = []
    for p in story["props"]:
        kind = p["kind"]
        if kind == "custom" and not p.get("parts"):
            kind = "box"
        size = CHAR_H * VOCAB["prop_sizes"][p["size"]]
        if kind in ("mountain", "volcano", "tower", "factory"):
            size *= 1.85
        elif kind in ("house", "tree", "wind_turbine"):
            size *= 1.35
        out.append({"id": p["id"], "kind": kind, "color": p["color"], "accent": p["accent"], "size": round(size, 1),
                    "cls": p["size"], "parts": p.get("parts") or []})
    return out


class Compiler:
    stage_x = 0.0
    spread = 1.0
    def __init__(self, story: dict, choreo: list[dict], words: list[list[dict]], duration: float, aspect: str, seed: int, options: dict):
        self.story, self.choreo, self.words = story, choreo, words
        self.duration, self.aspect, self.seed, self.options = duration, aspect, seed, options
        self.rng = random.Random(seed)
        self.W, self.H = SIZES[aspect]
        self.world = world_for(aspect)
        self.cast = build_cast(story, self.rng)
        separate_colors(self.cast)
        if story["look"] == "stickman":
            build_sticks(story, self.cast, random.Random(seed ^ 0x5EED))
        self.rules = RuleBook(story["format"])
        self.props = build_props(story)
        self.C = {c["id"]: c for c in self.cast}
        self.P = {p["id"]: p for p in self.props}
        self.actors: dict[str, dict] = {}
        self.objects: dict[str, dict] = {}
        self.state: dict[str, dict] = {}
        self.shots: list[dict] = []
        self.effects: list[dict] = []
        self.labels: list[dict] = []
        self.cues: list[dict] = []
        self.fixes: list[str] = []
        self.problems: list[str] = []
        self.multi = len(story["beats"]) > 1
        self.vrng = random.Random(seed ^ 0xB10C)
        self.used_fallback: list[str] = []
        self.last_actions: tuple = ()
        self.still_for: dict[str, int] = {}

    # ---- layout ----
    def spot(self, mark: str, depth: str) -> tuple[float, float, float]:
        y, s = DEPTH[depth]
        return round(self.stage_x + VOCAB["marks"][mark] * self.world["halfWidth"] * 0.82 * self.spread, 1), y, s

    def spot_for(self, eid: str, mark: str, depth: str) -> tuple[float, float, float]:
        return self.spot(mark, depth)

    def rests_on(self, eid: str, on: str) -> bool:
        return True

    def width_of(self, eid: str) -> float:
        if eid in self.C:
            return 190 * self.C[eid]["scale"]
        return self.P[eid]["size"] * 0.9

    def height_of(self, eid: str) -> float:
        st = self.state[eid]
        if eid in self.C:
            c = self.C[eid]
            h = 280 if c["kind"] in ("creature", "animal") else 420
            return h * c["scale"] * st["s"]
        return self.P[eid]["size"] * st["s"] * st.get("scale", 1)

    def focus_point(self, eid: str, size: str) -> tuple[float, float]:
        st = self.state[eid]
        if eid in self.P and st.get("holder"):
            hs = self.state[st["holder"]]
            k = hs["s"] * self.C[st["holder"]]["scale"]
            return hs["x"] + hs["facing"] * 130 * k, hs["y"] - 190 * k
        h = self.height_of(eid)
        base = st["y"] - st.get("lift", 0) * st["s"]
        frac = {"wide": 0.5, "full": 0.5, "medium": 0.62, "close": 0.8, "insert": 0.5}[size] if eid in self.C else 0.5
        return st["x"], base - h * frac

    # ---- tracks ----
    def ev(self, eid: str, t: float, k: str, **kw: Any) -> None:
        track = self.actors[eid] if eid in self.C else self.objects[eid]
        evs = track["events"]
        if evs and t < evs[-1]["t"]:
            t = evs[-1]["t"]
        evs.append({"t": round(t, 3), "k": k, **{a: (round(b, 3) if isinstance(b, float) else b) for a, b in kw.items()}})

    def cue(self, t: float, name: str | None, gain: float = 1.0) -> None:
        if name and 0 <= t < self.duration - 0.1:
            if self.cues and any(abs(c["t"] - t) < 0.12 for c in self.cues[-4:]):
                return
            self.cues.append({"t": round(t, 3), "sfx": name, "gain": gain})

    def place(self, eid: str, t: float, x: float, y: float, s: float, set_id: str, hidden: bool = False, lift: float = 0) -> None:
        x, lift = round(x, 1), round(lift, 1)
        facing = 1 if x <= self.stage_x else -1
        st = self.state.get(eid)
        if st is None:
            st = self.state[eid] = {"x": x, "y": y, "s": s, "set": set_id, "facing": facing, "visible": not hidden,
                                    "held": None, "holder": None, "lift": lift, "on": 0, "scale": 1.0, "pose": "idle", "emotion": "neutral"}
            if eid in self.C:
                base_emo = "worried" if (self.story.get("look") == "noir" or self.story.get("music") in ("tense", "mysterious")) else "neutral"
                actor = {"x": x, "y": y, "s": s, "facing": facing, "visible": not hidden, "pose": "idle", "emotion": base_emo, "events": []}
                if self.C[eid].get("identity"):
                    actor["identity"] = self.C[eid]["identity"]
                self.actors[eid] = actor
            else:
                self.objects[eid] = {"x": x, "y": y, "s": s, "visible": not hidden, "lift": lift, "on": 0, "fill": 0.3,
                                     "order": -1 if self.P[eid]["cls"] in ("furniture", "large") else 1, "events": []}
            return
        st.update(x=x, y=y, s=s, set=set_id, lift=lift)
        if eid in self.C:
            st["facing"] = facing
            self.ev(eid, t, "place", x=x, y=y, s=s, facing=facing)
            self.ev(eid, t, "show", on=not hidden, d=0.001)
        else:
            self.ev(eid, t, "place", x=x, y=y, s=s, lift=lift)
            self.ev(eid, t, "disappear" if hidden else "appear", d=0.001)
        st["visible"] = not hidden

    def stage(self, bi: int, beat: dict, ch: dict, t0: float) -> None:
        set_id = beat["set"]
        ids = beat["cast"] + beat["props"]
        blocking = ch["blocking"]
        entering = {e["actor"] for e in ch["events"] if e["do"] in ("enter", "appear")}
        fresh = []
        for eid in ids:
            st = self.state.get(eid)
            if st and eid in self.P and st.get("holder") and st["holder"] not in beat["cast"]:
                h = self.state[st["holder"]]
                self.drop(st["holder"], t0, h["x"] + 80, h["y"] + 1, h["s"])
            if st and st["set"] == set_id and eid not in blocking:
                if not st["visible"] and eid not in entering and not st.get("holder"):
                    self.ev(eid, t0, "show" if eid in self.C else "appear", **({"on": True} if eid in self.C else {}), d=0.001)
                    st["visible"] = True
                continue
            if st and eid in self.P and st.get("holder"):
                continue
            fresh.append(eid)

        # Surfaces first so things resting on them can follow.
        fresh.sort(key=lambda e: (e in self.P and self.P[e]["cls"] in ("handheld", "small"), e in self.P))
        taken = [(self.state[e]["x"], self.state[e]["y"], self.width_of(e)) for e in ids if e not in fresh and e in self.state]
        cast_new = [e for e in fresh if e in self.C]
        default_marks = {1: ["center"], 2: ["left", "right"], 3: ["left", "center", "right"]}.get(len(cast_new), ["center"])
        prop_marks = ["right", "left", "far_right", "far_left", "center"]
        if self.multi and self.vrng.random() < 0.5:
            flip = {"left": "right", "right": "left", "far_left": "far_right", "far_right": "far_left", "center": "center"}
            default_marks = [flip[m] for m in default_marks]
            prop_marks = [flip[m] for m in prop_marks]
        if self.multi and len(cast_new) == 1 and beat["props"] and self.vrng.random() < 0.5:
            default_marks = ["left" if prop_marks[0] == "right" else "right"]
        pi = 0
        # Place support surfaces (table, desk, counter, shelf, bench) before props that rest on them.
        fresh_ordered = sorted(fresh, key=lambda e: (0 if e in self.P and self.P[e]["kind"] in SURFACES else 1 if e in self.C else 2))
        for eid in fresh_ordered:
            b = blocking.get(eid)
            if b:
                mark, depth = b["mark"], b["depth"]
            elif eid in self.C:
                mark, depth = default_marks[cast_new.index(eid)], "middle"
            else:
                cls = self.P[eid]["cls"]
                mark = prop_marks[pi % len(prop_marks)]
                pi += 1
                depth = "back" if cls == "large" else "front" if cls in ("handheld", "small") else "middle"
            x, y, s = self.spot_for(eid, mark, depth)
            hidden = bool(b and b["hidden"]) or (eid in entering and (eid not in self.state or self.state[eid]["set"] != set_id))
            lift = 0.0
            if eid in self.P:
                on = b.get("on") if b else None
                kind_e = self.P[eid]["kind"]
                if not on and (self.P[eid]["cls"] in ("handheld", "small") or kind_e in TABLETOP):
                    surfaces = [o for o in beat["props"] if o != eid and o in self.state and self.state[o]["set"] == set_id
                                and self.P[o]["kind"] in ("table", "desk", "counter") and self.rests_on(eid, o)]
                    if surfaces:
                        # Prefer the closest surface in the same set, never dropping a tabletop object on the floor.
                        on = min(surfaces, key=lambda o: abs(self.state[o]["x"] - x))
                if on and on in self.state and self.state[on]["set"] == set_id and self.rests_on(eid, on):
                    o = self.state[on]
                    x, y, s = o["x"] + (self.rng.uniform(-0.2, 0.2) * self.P[on]["size"] * o["s"]), o["y"] + 0.5, o["s"]
                    lift = self.P[on]["size"] * VOCAB["surfaces"][self.P[on]["kind"]]
                elif self.P[eid]["kind"] in FLOATING:
                    lift = 220.0 if self.P[eid]["cls"] != "medium" else 260.0
            if not lift or (eid in self.P and self.P[eid]["kind"] in FLOATING):
                x = self.free_x(eid, x, y, taken)
                taken.append((x, y, self.width_of(eid)))
            self.place(eid, t0, x, y, s, set_id, hidden, lift)

        # Held props travel with their holder.
        for cid in beat["cast"]:
            held = self.state[cid].get("held")
            if held:
                self.state[held]["set"] = set_id
        # Face each other when two characters share a set.
        present = [c for c in beat["cast"] if self.state[c]["visible"]]
        if len(present) >= 2 and any(c in fresh for c in present):
            cx = sum(self.state[c]["x"] for c in present) / len(present)
            for c in present:
                st = self.state[c]
                f = 1 if st["x"] < cx else -1
                if f != st["facing"]:
                    st["facing"] = f
                    self.ev(c, t0, "face", facing=f)

    def free_x(self, eid: str, x: float, y: float, taken: list) -> float:
        lim = self.world["halfWidth"] * 0.78 * self.spread
        w = self.width_of(eid)
        for step in range(16):
            cand = x + ((step + 1) // 2) * 70 * (1 if step % 2 else -1)
            if abs(cand - self.stage_x) > lim and step:
                continue
            if all(abs(cand - tx) >= (w + tw) * 0.5 or abs(y - ty) > 60 for tx, ty, tw in taken):
                return round(cand, 1)
        return x

    def separate(self, cast: list[str], t0: float, t1: float) -> None:
        """Step apart any two characters left standing on top of each other."""
        live = sorted((c for c in cast if self.state[c]["visible"]), key=lambda c: self.state[c]["x"])
        for a, b in zip(live, live[1:]):
            sa, sb = self.state[a], self.state[b]
            need = (self.width_of(a) + self.width_of(b)) * 0.45
            if sb["x"] - sa["x"] >= need or abs(sa["y"] - sb["y"]) > 60:
                continue
            mover = b if sb["pose"] not in SEATED else a
            m = self.state[mover]
            evs = self.actors[mover]["events"]
            start = max(t0, evs[-1]["t"] + evs[-1].get("d", 0) if evs else t0)
            if start > t1 - 0.3:
                continue
            facing = m["facing"]
            nx = (sa["x"] + need) if mover == b else (sb["x"] - need)
            lim = self.world["halfWidth"] * 0.85 * self.spread
            nx = max(self.stage_x - lim, min(self.stage_x + lim, nx))
            end = self.walk(mover, start, nx, end=t1)
            m["facing"] = facing
            self.ev(mover, end, "face", facing=facing)

    # ---- actions ----
    def walk(self, cid: str, t: float, x: float, y: float | None = None, s: float | None = None, run: bool = False, end: float = 1e9) -> float:
        st = self.state[cid]
        dist = abs(x - st["x"])
        if dist < 8 and (y is None or abs(y - st["y"]) < 4):
            return t
        speed = 620 if run else 340
        d = max(0.35, min(1.6, dist / speed))
        d = max(0.25, min(d, end - t - 0.1))
        y = st["y"] if y is None else y
        s = st["s"] if s is None else s
        if st["pose"] in SEATED:
            self.pose(cid, t, "idle")
        self.ev(cid, t, "move", x=x, y=y, s=s, d=d, run=run)
        stride = 0.2 if run else 0.3
        kind = next((x["kind"] for x in self.story["sets"] if x["id"] == st["set"]), "")
        step = "step_hard" if VOCAB["sets"].get(kind) == "indoor" or kind == "city" else "step_soft" if kind in ("snow", "desert", "beach", "meadow", "forest", "jungle") else "step"
        if self.C[cid]["kind"] == "robot":
            step = "tap"
        for k in range(int(d / stride)):
            self.cue(t + k * stride, step, 0.5)
        if dist >= 8:
            st["facing"] = 1 if x > st["x"] else -1
        st.update(x=x, y=y, s=s)
        return t + d

    def pose(self, cid: str, t: float, name: str, **kw: Any) -> None:
        self.state[cid]["pose"] = name
        self.ev(cid, t, "pose", pose=name, **kw)

    def face(self, cid: str, t: float, target: str) -> None:
        st, o = self.state[cid], self.state[target]
        ox = self.state[o["holder"]]["x"] if o.get("holder") else o["x"]
        if abs(ox - st["x"]) > 5:
            st["facing"] = 1 if ox > st["x"] else -1
            self.ev(cid, t, "face", facing=st["facing"])

    def approach(self, cid: str, target: str, t: float, end: float, gap: float = 95, run: bool = False) -> float:
        holder = self.state[target].get("holder")
        if holder == cid:
            return t
        target = holder or target
        st, o = self.state[cid], self.state[target]
        side = -1 if st["x"] <= o["x"] else 1
        off = (gap + self.width_of(target) * 0.3) * o["s"]
        others = [v["x"] for k, v in self.state.items() if k in self.C and k not in (cid, target) and v["set"] == st["set"] and v["visible"]]
        if any(abs(o["x"] + side * off - ox) < 150 for ox in others) and not any(abs(o["x"] - side * off - ox) < 150 for ox in others):
            side = -side
        tx = o["x"] + side * off
        ty = o["y"] + 2
        # Leave time for the interaction that follows the approach.
        t = self.walk(cid, t, tx, ty, o["s"], run=run or abs(tx - st["x"]) > 420, end=min(end, max(t + 0.5, end - 0.8)))
        self.face(cid, t, target)
        return t

    def grab(self, cid: str, pid: str, t: float) -> None:
        self.state[cid]["held"] = pid
        self.state[pid]["holder"] = cid
        self.ev(cid, t, "hold", prop=pid)
        self.ev(pid, t, "held", on=True)

    def drop(self, cid: str, t: float, x: float, y: float, s: float, lift: float = 0) -> str:
        pid = self.state[cid]["held"]
        self.state[cid]["held"] = None
        o = self.state[pid]
        o.update(holder=None, x=x, y=y, s=s, lift=lift, visible=True, set=self.state[cid]["set"])
        self.ev(cid, t, "release")
        self.ev(pid, t, "held", on=False, x=x, y=y, s=s, lift=lift)
        return pid

    def act(self, e: dict, t: float, end: float, set_id: str, bi: int) -> None:
        a, do, tg = e["actor"], e["do"], e.get("target")
        if do == "effect":
            d = 0.6 if e["value"] in ("impact", "burst") else min(1.6, max(0.8, end - t))
            self.effects.append({"t": round(t, 3), "d": round(d, 3), "kind": e["value"], "target": tg,
                                 "from": a if a in self.state and a != tg else None, "set": set_id})
            self.cue(t, SFX.get(e["value"]), 0.7)
            return
        if do == "label":
            if any(l["t"] <= t < l["t"] + l["d"] for l in self.labels):
                return
            read = 0.6 + 0.35 * len(e["value"].split())
            self.labels.append({"t": round(t, 3), "d": round(max(read, 1.1, min(2.4, end - t)), 3), "text": e["value"], "target": tg, "set": set_id})
            self.cue(t, "tap", 0.4)
            return
        st = self.state[a]
        if a in self.P:
            self.prop_act(a, e, t, end)
            return
        if not st["visible"] and do != "enter":
            self.ev(a, t, "show", on=True, d=0.2)
            st["visible"] = True
        if do in ("move", "run"):
            if tg:
                self.approach(a, tg, t, end, run=do == "run")
            else:
                x, _, _ = self.spot(e["to"], "middle")
                others = [(o["x"], o["y"], self.width_of(k)) for k, o in self.state.items()
                          if k != a and k in self.C and o["set"] == set_id and o["visible"]]
                x = self.free_x(a, x, st["y"], others)
                self.walk(a, t, x, run=do == "run", end=end)
        elif do == "enter":
            if st["visible"]:
                # Already on stage: walk to the mark instead of popping off screen.
                if e["to"]:
                    self.walk(a, t, self.spot(e["to"], "middle")[0], end=end)
                return
            x, y, s = self.spot(e["to"] or "center", "middle") if e["to"] else (st["x"], st["y"], st["s"])
            edge = -1 if x <= self.stage_x else 1
            ex = self.stage_x + edge * (self.world["halfWidth"] + 220)
            self.ev(a, t, "place", x=ex, y=y, s=s, facing=-edge)
            self.ev(a, t, "show", on=True, d=0.001)
            st.update(x=ex, y=y, s=s, visible=True)
            self.walk(a, t, x, run=True, end=end)
        elif do == "exit":
            edge = -1 if st["x"] <= self.stage_x else 1
            t2 = self.walk(a, t, self.stage_x + edge * (self.world["halfWidth"] + 260), run=True, end=end)
            self.ev(a, t2, "show", on=False, d=0.001)
            st["visible"] = False
        elif do == "pose":
            evs = self.actors[a]["events"]
            if self.multi and evs and evs[-1]["k"] == "move" and not evs[-1].get("instant"):
                t = max(t, min(end - 0.3, evs[-1]["t"] + evs[-1].get("d", 0)))
            if tg:
                self.face(a, t, tg)
            self.pose(a, t, e["value"])
            self.cue(t, SFX.get(e["value"]), 0.6)
            if e["value"] in ("jump", "throw", "reach", "bow", "strike", "eat"):
                st["pose"] = "hold" if st.get("held") else "idle"
        elif do == "feel":
            st["emotion"] = e["value"]
            self.ev(a, t, "emotion", emotion=e["value"])
        elif do == "face":
            self.face(a, t, tg)
        elif do == "pick_up":
            o = self.state[tg]
            if o.get("holder") == a:
                return
            if o.get("holder"):
                self.fixes.append(f"beat {bi}: {tg} was held by {o['holder']}; handed over")
                self.give(o["holder"], a, t, end)
                return
            if st.get("held"):
                self.drop(a, t, st["x"] - st["facing"] * 60, st["y"] + 1, st["s"])
            if not o["visible"]:
                self.ev(tg, t, "appear", d=0.2)
                o["visible"] = True
            t = self.approach(a, tg, t, end, gap=70)
            if o["lift"] < 40:
                d = max(0.1, min(1.0, end - t - 0.05))
                self.pose(a, t, "pick_up", dur=d)
                t2 = t + d / 2
                self.grab(a, tg, t2)
                st["pose"] = "hold"
            else:
                self.pose(a, t, "reach")
                t2 = min(end - 0.05, t + 0.3)
                self.grab(a, tg, t2)
                self.pose(a, t2, "hold")
            self.cue(t2, material_sound(self.P[tg]["kind"], "pop"))
        elif do == "put_down":
            if not st.get("held"):
                self.problems.append(f"beat {bi}: {a} has nothing to put down")
                return
            land = material_sound(self.P[st["held"]]["kind"], "thud")
            if tg in self.P and self.P[tg]["kind"] in VOCAB["surfaces"]:
                t = self.approach(a, tg, t, end, gap=40)
                o = self.state[tg]
                self.pose(a, t, "give")
                t = min(end - 0.05, t + 0.25)
                self.drop(a, t, o["x"], o["y"] + 0.5, o["s"], self.P[tg]["size"] * VOCAB["surfaces"][self.P[tg]["kind"]])
                self.pose(a, min(end - 0.02, t + 0.2), "idle")
            else:
                d = max(0.1, min(1.0, end - t - 0.05))
                self.pose(a, t, "put_down", dur=d)
                t += d / 2
                self.drop(a, t, st["x"] + st["facing"] * 90 * st["s"] * self.C[a]["scale"], st["y"] + 1, st["s"])
                st["pose"] = "idle"
            self.cue(t, land, 0.6)
        elif do == "give":
            if not st.get("held"):
                self.problems.append(f"beat {bi}: {a} has nothing to give")
                return
            self.give(a, tg, t, end)
        elif do == "throw":
            if not st.get("held"):
                self.pose(a, t, "throw")
                self.problems.append(f"beat {bi}: {a} has nothing to throw")
                return
            if tg:
                self.face(a, t, tg)
                o = self.state[self.state[tg].get("holder") or tg]
                tx, ty, ts_ = o["x"], o["y"] + 1, o["s"]
                if tg in self.C:
                    tx -= st["facing"] * 70 * o["s"]
            else:
                tx = self.spot(e["to"], "middle")[0] if e["to"] else st["x"] + st["facing"] * 300
                ty, ts_ = st["y"] + 1, st["s"]
                st["facing"] = 1 if tx > st["x"] else -1
                self.ev(a, t, "face", facing=st["facing"])
            self.pose(a, t, "throw")
            t2 = min(end - 0.05, t + 0.45)
            k = self.C[a]["scale"]
            pid = self.drop(a, t2, st["x"] + st["facing"] * 120 * st["s"] * k, st["y"] + 1, st["s"], 300 * k)
            # Dynamic parabolic flight arc so launched/thrown objects actually soar through the sky.
            flight_d = 0.95 if end - t2 >= 1.15 else max(0.55, (end - t2) * 0.8)
            arc_h = max(240.0, min(360.0, abs(tx - st["x"]) * 0.55 + 160.0))
            self.ev(pid, t2, "move", x=tx, y=ty, s=ts_, d=round(flight_d, 3), arc=round(arc_h, 1), lift=0)
            if t2 + flight_d + 0.35 < end:
                self.ev(pid, round(t2 + flight_d, 3), "bounce", d=0.35)
            self.state[pid]["lift"] = 0
            self.state[pid].update(x=tx, y=ty, s=ts_)
            self.cue(t2, "whoosh")
            self.cue(t2 + flight_d, material_sound(self.P[pid]["kind"], "thud"), 0.7)
        elif do == "sit_on":
            o = self.state[tg]
            t = self.walk(a, t, o["x"], o["y"] + 2, o["s"], end=end)
            kind = self.P[tg]["kind"]
            if kind == "chair":
                self.ev(tg, t, "flip", flip=st["facing"])
            seat = self.P[tg]["size"] * VOCAB["seats"].get(kind, 0.45) * o.get("scale", 1) / self.C[a]["scale"]
            self.pose(a, t, "sit", seat=round(seat, 1))
            self.cue(t, material_sound(kind, "thud"), 0.4)
        elif do in ("ride", "push"):
            o = self.state[tg]
            if o.get("holder"):
                self.face(a, t, tg)
                self.pose(a, t, "reach")
                st["pose"] = "hold" if st.get("held") else "idle"
                return
            if not o["visible"]:
                self.ev(tg, t, "appear", d=0.2)
                o["visible"] = True
            lim = self.world["halfWidth"] * 0.75 * self.spread
            mark = e.get("to") or ("left" if o["x"] > self.stage_x else "right")
            tx = max(self.stage_x - lim, min(self.stage_x + lim, self.spot(mark, "middle")[0]))
            if abs(tx - o["x"]) < 120:
                tx = self.stage_x + (-lim if o["x"] > self.stage_x else lim) * 0.8
            if do == "ride":
                t = self.walk(a, t, o["x"], o["y"] + 2, o["s"], end=min(end, t + 0.9))
                seat = self.P[tg]["size"] * 0.45 / self.C[a]["scale"]
                self.pose(a, t, "sit", seat=round(seat, 1))
                d = max(0.3, min(1.4, end - t - 0.1))
                self.ev(a, t, "move", x=tx, y=st["y"], s=st["s"], d=d, instant=True)
                self.ev(tg, t, "move", x=tx, d=d)
                st.update(x=tx, facing=1 if tx > o["x"] else -1)
                o["x"] = tx
            else:
                way = 1 if tx > o["x"] else -1
                off = 95 * o["s"] + self.width_of(tg) * 0.3
                t = self.walk(a, t, o["x"] - way * off, o["y"] + 2, o["s"], end=min(end, t + 0.9))
                self.face(a, t, tg)
                self.pose(a, t, "push")
                d = max(0.3, min(1.2, end - t - 0.1))
                self.ev(tg, t, "move", x=tx, d=d)
                # Keep the pushing pose while walking behind the prop.
                self.ev(a, t, "move", x=tx - way * off, y=st["y"], s=st["s"], d=d, instant=True)
                st["x"] = tx - way * off
                o["x"] = tx
                self.pose(a, min(end - 0.02, t + d + 0.1), "hold" if st.get("held") else "idle")
            self.cue(t, SFX.get(do), 0.6)
        elif do == "inspect":
            o = self.state[tg]
            if not o.get("holder"):
                t = self.approach(a, tg, t, end, gap=80)
            else:
                self.face(a, t, tg)
            self.pose(a, t, "inspect")
            self.cue(t, SFX["inspect"], 0.4)
        elif do == "use":
            o = self.state[tg]
            if o.get("holder") != a:
                if o.get("holder"):
                    self.face(a, t, tg)
                else:
                    t = self.approach(a, tg, t, end, gap=70)
                self.pose(a, t, "crouch" if o["lift"] < 40 and self.P[tg]["cls"] in ("handheld", "small") else "reach")
            if st["pose"] == "reach":
                st["pose"] = "hold" if st.get("held") else "idle"
            elif st["pose"] == "crouch":
                self.pose(a, min(end - 0.02, t + 0.8), "hold" if st.get("held") else "idle")
            self.ev(tg, min(end - 0.05, t + 0.2), "activate", d=0.4)
            o["on"] = 1
            self.cue(t + 0.2, material_sound(self.P[tg]["kind"], "click"))

    def give(self, a: str, b: str, t: float, end: float) -> None:
        pid = self.state[a]["held"]
        t = self.approach(a, b, t, end, gap=90)
        self.face(b, t, a)
        if self.state[b].get("held"):
            sb = self.state[b]
            self.drop(b, t, sb["x"] - sb["facing"] * 60, sb["y"] + 1, sb["s"])
        self.pose(a, t, "give")
        self.pose(b, t, "reach")
        t2 = min(end - 0.05, t + 0.3)
        self.state[a]["held"] = None
        self.ev(a, t2, "release")
        self.grab(b, pid, t2)
        self.pose(b, t2, "hold")
        self.pose(a, min(end - 0.02, t2 + 0.2), "idle")
        self.cue(t2, material_sound(self.P[pid]["kind"], "pop"))

    def prop_act(self, pid: str, e: dict, t: float, end: float) -> None:
        st, do = self.state[pid], e["do"]
        if st.get("holder") and do in ("move", "fall", "float"):
            # Release a held prop before launching/moving it instead of leaving it frozen at hand level.
            holder = st["holder"]
            hst = self.state[holder]
            hk = self.C[holder]["scale"]
            self.drop(holder, t, hst["x"] + hst["facing"] * 80 * hst["s"] * hk, hst["y"] + 1, hst["s"], 260 * hk)
        elif st.get("holder") and do in ("disappear", "appear"):
            self.problems.append(f"beat: {pid} cannot {do} while held by {st['holder']}")
            return
        if do == "move":
            if e.get("target"):
                o = self.state[e["target"]]
                x = o["x"] + (90 if st["x"] > o["x"] else -90)
            else:
                x = self.spot(e["to"], "middle")[0]
            d = max(0.4, min(1.2, abs(x - st["x"]) / 500, end - t))
            self.ev(pid, t, "move", x=x, d=d)
            # Anything resting on a moving surface travels with it.
            if self.P[pid]["kind"] in VOCAB["surfaces"]:
                top = self.P[pid]["size"] * VOCAB["surfaces"][self.P[pid]["kind"]]
                for oid, o in self.state.items():
                    if (oid in self.P and oid != pid and o["set"] == st["set"] and not o.get("holder")
                            and abs(o["lift"] - top) < 1 and abs(o["x"] - st["x"]) < self.P[pid]["size"] * st["s"] * 0.5):
                        o["x"] += x - st["x"]
                        self.ev(oid, t, "move", x=o["x"], d=d)
            st["x"] = x
        else:
            d = {"fill": 1.2, "spin": 0.9, "bounce": 0.9, "float": 0.8}.get(do, 0.5)
            kw: dict[str, Any] = {"d": d}
            if do == "float":
                kw["lift"] = max(180.0, st["lift"])
                st["lift"] = kw["lift"]
            if do == "fall":
                if st["lift"] <= 0:
                    self.ev(pid, t, "float", lift=160.0, d=0.001)
                st["lift"] = 0
            if self.multi and (do == "activate" and st["on"] or do == "fill" and st.get("filled") or do == "break" and st.get("broken")):
                # Already in this state: give the repeat its own visible beat.
                self.ev(pid, t, "shake" if do == "break" else "pulse", d=0.5)
            self.ev(pid, t, do, **kw)
            if do == "break": st["broken"] = True
            if do == "appear": st["visible"] = True
            if do == "disappear": st["visible"] = False
            if do == "activate": st["on"] = 1
            if do == "fill": st["filled"] = True
            if do == "deactivate": st["on"] = 0
            if do == "grow": st["scale"] *= 1.45
            if do == "shrink": st["scale"] *= 0.65
        kind = self.P[pid]["kind"]
        snd = SFX.get(do)
        if do in ("appear", "activate", "move", "fall", "pulse", "glow"):
            snd = material_sound(kind, snd)
        elif do == "break" and material_sound(kind, "") in ("glass", "wood", "metal"):
            snd = material_sound(kind, snd)
        self.cue(t, snd, 0.8)

    # ---- camera ----
    def frame(self, focus: str, size: str, ids: list[str]) -> dict:
        zoom = VOCAB["shot_sizes"][size]
        base, anchor = self.world["base"], self.world["anchorY"]
        visible = [i for i in ids if self.state[i]["visible"] and not self.state[i].get("holder")] or ids
        if focus == "all" or size == "wide":
            xs = [self.state[i]["x"] for i in visible]
            cx = (min(xs) + max(xs)) / 2 if xs else 0
            span = (max(xs) - min(xs) + 300) if xs else 300
            zoom = min(zoom, max(1.0, (self.W / base) / span)) if focus == "all" else zoom
            return {"x": self.stage_x + (cx - self.stage_x) * 0.6, "y": 0.0, "zoom": zoom}
        if focus in self.P:
            h = self.height_of(focus)
            # Fit the prop to a sensible share of the frame.
            want = {"full": 0.3, "medium": 0.4, "close": 0.5, "insert": 0.6}[size]
            zoom = max(1.0, min(2.6, (min(self.W, self.H) * want) / max(1, h * base)))
            if self.multi:
                # Each size gets its own band, so small props do not all clamp to the closest view.
                lo, hi = PROP_ZOOM[size]
                k = {"handheld": 1.0, "small": 0.9, "medium": 0.6, "furniture": 0.35, "large": 0.1}[self.P[focus]["cls"]]
                zoom = lo + (hi - lo) * k
                fit = (min(self.W, self.H) * want * 1.2) / max(1, h * base)
                zoom = max(lo, min(zoom, fit))
        fx, fy = self.focus_point(focus, size)
        target_y = self.H * (0.42 if self.aspect == "9:16" else 0.45)
        cy = fy - (target_y - anchor) / (base * zoom)
        if self.multi and focus in self.P and size != "insert":
            # Keep the head of a character standing beside the prop in frame.
            for i in visible:
                if i not in self.C or abs(self.state[i]["x"] - fx) > 0.75 * self.W / 2 / (base * zoom):
                    continue
                head, feet = self.state[i]["y"] - self.height_of(i) * 1.05, self.state[i]["y"]
                zoom = max(1.0, min(zoom, self.H * 0.86 / ((feet - head) * base)))
                k = base * zoom
                cy = fy - (target_y - anchor) / k
                top = cy - anchor / k
                if head < top + self.H * 0.06 / k:
                    cy = head - self.H * 0.06 / k + anchor / k
                feet_y = anchor + (feet - cy) * k
                if feet_y > self.H * 0.97:
                    cy += (feet_y - self.H * 0.97) / k
                break
        return {"x": fx, "y": cy, "zoom": zoom}

    def clamp_cam(self, c: dict) -> dict:
        pr, tr = self.world["panRange"], self.world["tiltRange"]
        zoom = max(1.0, min(2.8, c["zoom"]))
        # Wide shots stay near the resting framing so the floor line holds.
        reach = min(1.0, 0.25 + (zoom - 1.0))
        return {"x": round(max(-pr, min(pr, c["x"])), 1), "y": round(max(-tr * reach, min(tr * 0.5 * reach, c["y"])), 1),
                "zoom": round(zoom, 3)}

    def camera(self, shot: dict, ids: list[str]) -> dict:
        f = self.frame(shot["focus"], shot["size"], ids)
        mv = shot["move"]
        a, b = dict(f), dict(f)
        ease, follow = "smooth", None
        pan = self.world["halfWidth"] * 0.22 / max(1.0, f["zoom"] * 0.8)
        if mv == "push_in":
            a["zoom"] *= 0.94; b["zoom"] *= 1.14
        elif mv == "pull_out":
            a["zoom"] *= 1.18; b["zoom"] *= 0.95
        elif mv == "pan_left":
            a["x"] += pan; b["x"] -= pan
        elif mv == "pan_right":
            a["x"] -= pan; b["x"] += pan
        elif mv == "rise":
            a["y"] += 70; b["y"] -= 70
        elif mv == "descend":
            a["y"] -= 70; b["y"] += 70
        elif mv == "orbit":
            a["x"] -= pan * 0.8; b["x"] += pan * 0.8; a["zoom"] *= 1.05; b["zoom"] *= 1.1
        elif mv == "snap_zoom":
            a["zoom"] = max(1.0, f["zoom"] * 0.75); ease = "snap"
        elif mv == "follow" and shot["focus"] != "all":
            follow = shot["focus"]
            if follow in self.P and self.state[follow].get("holder"):
                follow = self.state[follow]["holder"]
        elif mv == "hold":
            b["zoom"] *= 1.02
        else:
            d = 1 if self.rng.random() > 0.5 else -1
            a["x"] -= d * pan * 0.35; b["x"] += d * pan * 0.35; b["zoom"] *= 1.04
        cam = {"from": self.clamp_cam(a), "to": self.clamp_cam(b), "ease": ease, "move": mv, "angle": shot.get("angle") or "eye"}
        if follow:
            cam["follow"] = follow
        return cam

    # ---- main ----
    def begin_beat(self, bi: int, beat: dict, ch: dict, t0: float, t1: float) -> None:
        self.stage(bi, beat, ch, t0)

    def shot_cuts(self, bi: int, beat: dict, cuts: list, t1: float) -> list:
        return self.split_long_shots(cuts, t1)

    def shot_camera(self, bi: int, beat: dict, s: dict, cam: dict, tr: str, cs: float, ce: float) -> tuple[dict, str]:
        return cam, tr

    def own_focus(self, s: dict, beat: dict) -> bool:
        return not s.get("split")

    def group_shot(self, s: dict, recent: list[dict], beat: dict) -> bool:
        """Honour a group framing on opening, a new place, or now and then."""
        if s.get("split") or len(beat["cast"]) + len(beat["props"]) < 2:
            return False
        if s["size"] not in ("wide", "full"):
            return False
        if not self.shots or not recent:
            return True
        return len(self.shots) >= 3 and all(sh["focus"] != "all" and sh["size"] != "wide" for sh in self.shots[-3:])

    def vary_camera(self, bi, beat, s, ids, cam, recent, cs, ce, tr) -> dict:
        """Check the final framing against the last few shots and move away from repeats."""
        clash = lambda c: any(same_camera(c, sh["camera"], self.W, self.world["base"]) for sh in recent)
        if not recent or not clash(cam) or self.settled(bi, s, cs):
            return cam
        live = [i for i in ids if self.state[i]["visible"] and not self.state[i].get("holder")]
        sizes = [NEXT_SIZE[s["size"]], *{"wide": ("close", "full"), "full": ("close", "wide"), "medium": ("wide", "full"),
                                          "close": ("medium", "wide"), "insert": ("close", "wide")}[s["size"]]]
        others = [i for i in live if i != s["focus"] and i in self.C] + [i for i in live if i != s["focus"] and i in self.P]
        # Alternate between changing size and changing subject so the variety is not one fixed cycle.
        resize = [(s["focus"], z) for z in dict.fromkeys(sizes)]
        shift = [(o, z) for o in others[:2] for z in dict.fromkeys((s["size"], "medium", "full", "close"))]
        options = shift + resize if bi % 2 and shift else resize + shift
        for focus, size in options:
            trial = {**s, "focus": focus, "size": size, "vary": True}
            if focus in self.P and focus != s["focus"] and self._crops_heads(beat, trial, ids):
                continue
            c2, _ = self.shot_camera(bi, beat, trial, self.camera(trial, ids), tr, cs, ce)
            if not clash(c2):
                s.update({k: trial[k] for k in ("focus", "size", "angle")})
                self.fixes.append(f"beat {bi}: reframed away from a repeated view")
                return c2
        return cam

    def _crops_heads(self, beat: dict, s: dict, ids: list[str]) -> bool:
        f = self.clamp_cam(self.frame(s["focus"], s["size"], ids))
        k = self.world["base"] * f["zoom"]
        top = f["y"] - self.world["anchorY"] / k
        half = self.W / 2 / k
        for c in beat["cast"]:
            st = self.state[c]
            if st["visible"] and abs(st["x"] - f["x"]) < half:
                head = st["y"] - self.height_of(c)
                if head < top < st["y"]:
                    return True
        return False

    def settled(self, bi: int, s: dict, cs: float) -> bool:
        return False

    def compile(self) -> dict:
        spans = beat_spans(self.words, self.duration)
        self.spans = spans
        prev_set = None
        prev_shot = None
        for bi, (beat, ch) in enumerate(zip(self.story["beats"], self.choreo)):
            t0, t1 = spans[bi]
            words = self.words[bi]
            set_id = beat["set"]
            self.begin_beat(bi, beat, ch, t0, t1)
            ids = list(beat["cast"]) + list(beat["props"])
            for c in beat["cast"]:
                h = self.state[c].get("held")
                if h and h not in ids:
                    ids.append(h)

            events = list(ch["events"])
            change = beat.get("change")
            weak = self.multi and all(e["do"] == "effect" for e in events if self.visible(e))
            if not events or not any(self.visible(e) for e in events) or weak:
                events = self.fallback_events(beat) + events
                self.fixes.append(f"beat {bi}: added a visible change")
            elif change and not covers_change(change, events):
                extra = self.change_event(beat)
                if extra:
                    extra["at"] = min(1, len(words) - 1) if events else 0
                    events = sorted([*events, extra], key=lambda e: e["at"])
                    self.fixes.append(f"beat {bi}: acted out {change['subject']} {change['action']}")
            if bi == 0 and events and events[0]["at"] > 1:
                first = next((e for e in events if self.visible(e)), None)
                if self.multi and first and first["do"] not in ("appear", "enter", "disappear", "exit"):
                    events = [{**first, "at": 0}, *[e for e in events if e is not first]]
                else:
                    events.insert(0, {**self.fallback_events(beat)[0], "at": 0})
                self.fixes.append("beat 0: added an opening action")
            events = self.vary_actions(bi, beat, events)
            events = self.reblock(bi, beat, ch, events)

            # Speakers gesture while talking unless told otherwise.
            sp = beat.get("speaker")
            if sp and not any(e["actor"] == sp and e["do"] in ("pose", "sit_on", "pick_up", "use", "ride", "push", "inspect") for e in events):
                if self.state[sp]["pose"] not in (*SEATED, "hold"):
                    self.pose(sp, t0, "talk")
            for c in beat["cast"]:
                if c != sp and self.state[c]["pose"] == "talk":
                    self.pose(c, t0, "idle")
                # Listeners turn toward whoever is speaking.
                if sp and c != sp and self.state[c]["visible"] and self.state[sp]["visible"] and self.state[c]["pose"] not in SEATED:
                    if not any(e["actor"] == c and e["do"] in ("face", "move", "run", "exit") for e in events):
                        self.face(c, t0, sp)

            # Shot boundaries inside the beat.
            cuts = [(t0, ch["shots"][0])]
            for s in ch["shots"][1:]:
                ct = words[min(s["at"], len(words) - 1)]["s"]
                if ct - cuts[-1][0] >= 1.2 and t1 - ct >= 1.2:
                    cuts.append((ct, s))
            cuts = self.shot_cuts(bi, beat, cuts, t1)

            pending = []
            for e in events:
                et = words[min(e["at"], len(words) - 1)]["s"]
                et = max(t0, min(et - 0.08, t1 - 0.4))
                pending.append((et, e))
            pending = stagger(pending, t1)
            reacted = {e["actor"] for e in events if e["actor"] in self.C and e["do"] not in ("effect", "label")} | {e["target"] for e in events if e["do"] == "give"}

            for si, (cs, s) in enumerate(cuts):
                ce = cuts[si + 1][0] if si + 1 < len(cuts) else t1
                s = dict(s)
                if prev_shot and prev_set == set_id and s["size"] == prev_shot["size"] and s["focus"] == prev_shot["focus"]:
                    s["size"] = {"wide": "medium", "full": "medium", "medium": "close", "close": "full", "insert": "medium"}[s["size"]]
                    self.fixes.append(f"beat {bi}: varied a repeated framing")
                if not self.shots and s["move"] == "hold":
                    s["move"] = "push_in"
                tr = s["transition"]
                if prev_set == set_id and (si > 0 or tr not in ("flash", "zoom")):
                    glide = tr == "glide" or (self.story["look"] == "stickman" and tr == "cut")
                    tr = "glide" if glide else "cut"
                if prev_set is not None and prev_set != set_id and tr in ("cut", "glide") and si == 0:
                    tr = "whip" if self.story["format"] in ("promo", "explainer") else "fade"
                if not self.shots:
                    tr = "cut"
                # Apply this shot's events before framing, so the camera sees where things end up.
                now = [p for p in pending if cs <= p[0] < ce or (si == 0 and p[0] < cs)]
                if self.multi and s.get("split") and not any(self.visible(e) for _, e in now):
                    follow = self.follow_up(beat, events)
                    if follow:
                        now = [(cs + 0.1, follow), *now]
                        self.fixes.append(f"beat {bi}: gave a split shot its own action")
                for et, e in now:
                    self.act(e, et, t1, set_id, bi)
                    self.react(e, et, t1, beat["cast"], reacted)
                pending = [p for p in pending if p[0] >= ce]
                self.separate(beat["cast"], cs, ce)
                subject = self.subject_of(now, beat, ids)
                acted = any(s["focus"] in (e.get("actor"), e.get("target")) for _, e in now if self.visible(e))
                recent = [sh for sh in self.shots[-3:] if sh["set"] == set_id]
                if self.multi and s["focus"] == "all" and self.group_shot(s, recent, beat):
                    pass
                elif (self.multi and s["focus"] in ids and subject and not acted
                      and not any(sh["focus"] == s["focus"] for sh in self.shots[-2:]) and self.own_focus(s, beat)):
                    pass  # The choreographer chose a fresh subject for this shot.
                elif subject and (s["focus"] == "all" or s["focus"] not in ids or not acted):
                    s["focus"] = subject
                if s["focus"] != "all" and not self.state[s["focus"]]["visible"] and not self.state[s["focus"]].get("holder"):
                    alt = [i for i in ids if self.state[i]["visible"]]
                    s["focus"] = alt[0] if alt else "all"
                # Focus can land back on the previous framing; vary again after that rewrite.
                if prev_shot and prev_set == set_id and s["size"] == prev_shot["size"] and s["focus"] == prev_shot["focus"]:
                    s["size"] = {"wide": "medium", "full": "medium", "medium": "close", "close": "full", "insert": "medium"}.get(s["size"], "medium")
                    self.fixes.append(f"beat {bi}: varied a repeated framing")
                focus = s["focus"]
                moving = focus in self.C and any(e["actor"] == focus and e["do"] in ("move", "run") for _, e in now)
                emotion = self.state[focus]["emotion"] if focus in self.C else None
                labelled = any(e["do"] == "label" for _, e in now)
                self.fixes += [f"beat {bi}: {n}" for n in self.rules.camera(s, beat["role"], moving, emotion, labelled)]
                cam = self.camera(s, ids)
                if tr == "glide" and s["move"] == "snap_zoom":
                    tr = "cut"
                cam, tr = self.shot_camera(bi, beat, s, cam, tr, cs, ce)
                if self.multi and not cam.get("continuous"):
                    cam = self.vary_camera(bi, beat, s, ids, cam, recent, cs, ce, tr)
                if tr in ("whip", "slide", "zoom"):
                    self.cue(cs, "whoosh", 0.8)
                self.shots.append({"start": round(cs, 3), "end": round(ce, 3), "set": set_id, "beat": bi, "role": beat["role"],
                                   "cast": list(beat["cast"]), "props": [i for i in ids if i in self.P],
                                   "speaker": sp, "camera": cam, "transition": tr, "size": s["size"], "focus": s["focus"]})
                prev_shot, prev_set = s, set_id

            for x in ch.get("expect", []):
                st = self.state[x["id"]]
                want = x["state"]
                ok = True
                if want.startswith("held_by:"):
                    ok = st.get("holder") == want.split(":", 1)[1].strip()
                elif want == "visible":
                    ok = st["visible"]
                elif want == "hidden":
                    ok = not st["visible"]
                elif want == "on":
                    ok = bool(st.get("on"))
                if not ok:
                    self.problems.append(f"beat {bi}: expected {x['id']} to be {want}")

        # A prop dropped during a beat stays drawable for the rest of that beat.
        for sh in self.shots:
            for other in self.shots:
                if other["beat"] == sh["beat"]:
                    for pid in other["props"]:
                        if pid not in sh["props"]:
                            sh["props"].append(pid)

        all_words = [w for ws in self.words for w in ws]
        montage = self.story.get("story_mode") == "montage"
        # A montage has no voice, so its captions are the script and always stay on.
        captions = self.captions() if self.options.get("captions", True) or montage else []
        film = {
            "engine": ENGINE, "version": 1, "title": self.story["title"], "format": self.story["format"],
            "width": self.W, "height": self.H, "fps": FPS, "duration": self.duration, "seed": self.seed,
            "look": self.story["look"], "visual_technique": self.story.get("visual_technique"), "palette": self.story["palette"], "world": self.world,
            "sets": [{k: s[k] for k in ("id", "kind", "time", "weather", "tint")} for s in self.story["sets"]],
            "cast": self.cast, "props": self.props, "actors": self.actors, "objects": self.objects,
            "shots": self.shots, "effects": self.effects, "labels": self.labels,
            "words": all_words, "captions": captions,
            "captionY": 0.82 if self.aspect == "9:16" else 0.9,
            "sound": {"enabled": self.options.get("sound", True), "music": self.story["music"], "shift": self.story.get("music_shift"), "cues": sorted(self.cues, key=lambda c: c["t"]),
                      "sections": [{"t": sh["start"], "role": sh["role"]} for i, sh in enumerate(self.shots) if i == 0 or sh["beat"] != self.shots[i - 1]["beat"]]},
        }
        film["checks"] = check_film(film, self.problems, self.fixes)
        return film

    def react(self, e: dict, t: float, end: float, cast: list[str], reacted: set) -> None:
        """Bystanders respond to a big moment a beat after it lands."""
        feeling = reaction_to(e)
        if not feeling:
            return
        source = e.get("target") if e["do"] == "effect" else e["actor"]
        delay = 0.2
        for c in cast:
            st = self.state[c]
            if c in reacted or c in (e["actor"], e.get("target")) or not st["visible"] or t + delay > end - 0.2:
                continue
            reacted.add(c)
            if st["pose"] not in SEATED and source in self.state:
                self.face(c, t + delay, source)
            st["emotion"] = feeling
            self.ev(c, t + delay, "emotion", emotion=feeling)
            delay += 0.1

    def visible(self, event: dict) -> bool:
        if self.multi and event.get("do") == "pose" and event.get("value") == "idle":
            return False
        return event.get("do") not in ("feel", "face", "label")

    def subject_of(self, events: list, beat: dict, ids: list[str]) -> str | None:
        change = beat.get("change") or {}
        if self.multi and change.get("subject") in ids and any(e["actor"] == change["subject"] for _, e in events):
            return change.get("target") if change.get("target") in self.P and change["action"] in ("use", "pick_up") else change["subject"]
        for _, event in events:
            if not self.visible(event):
                continue
            for key in ("target", "actor"):
                sid = event.get(key)
                if sid in ids and sid in self.P:
                    return sid
            if event.get("actor") in ids:
                return event["actor"]
        if self.multi:
            live = [i for i in ids if self.state.get(i, {}).get("visible")]
            before = self.shots[-1]["focus"] if self.shots else None
            order = [change.get("subject"), *named(f"{beat.get('intent', '')} {beat['narration']}",
                                                   [x for x in self.story["cast"] + self.story["props"] if x["id"] in live]), *live]
            for i in order:
                if i in live and i != before:
                    return i
        if beat["props"]:
            return beat["props"][0]
        return beat["cast"][0] if beat["cast"] else None

    def split_long_shots(self, cuts: list, t1: float) -> list:
        """Keep a shot from holding one picture while the story should move on."""
        out = []
        for i, (cs, shot) in enumerate(cuts):
            end = cuts[i + 1][0] if i + 1 < len(cuts) else t1
            out.append((cs, shot))
            while end - out[-1][0] > 5.0:
                length = end - out[-1][0]
                split_at = out[-1][0] + 4.0
                if end - split_at < 1.2:
                    split_at = out[-1][0] + length / 2
                nxt = dict(out[-1][1])
                nxt["size"] = {"wide": "medium", "full": "medium", "medium": "close", "close": "full", "insert": "medium"}.get(out[-1][1]["size"], "medium")
                nxt["transition"] = "cut"
                nxt["split"] = True
                out.append((split_at, nxt))
        return out

    def _away(self, eid: str) -> str:
        return "right" if (self.state.get(eid) or {}).get("x", 0) < self.stage_x else "left"

    def change_event(self, beat: dict) -> dict | None:
        """Turn the director's change into one event that fits the current world state."""
        ch = beat.get("change")
        if not ch or ch.get("subject") not in self.state:
            return None
        a, do, tg = ch["subject"], ch["action"], ch.get("target")
        if do == "pose":
            return self._event(a, "pose", tg, ch.get("value") or ROLE_POSES.get(beat["role"], ("point",))[0])
        return self._fit(a, do, tg, beat)

    def _event(self, a: str, do: str, tg: str | None = None, value: str = "", to: str | None = None) -> dict:
        return {"at": 0, "actor": a, "do": do, "target": tg, "value": value, "to": to}

    def _fit(self, a: str, do: str, tg: str | None, beat: dict) -> dict:
        st = self.state[a]
        if a in self.P:
            if st.get("holder") and do in ("disappear", "appear"):
                do = "glow"
            if do == "activate" and st.get("on"):
                do = "pulse"
            if do == "fill" and st.get("filled"):
                do = "pulse"
            if do == "grow" and st.get("scale", 1) > 1.6:
                do = "glow"
            if do == "shrink" and st.get("scale", 1) < 0.5:
                do = "shake"
            if do == "break" and not (beat.get("change") or {}).get("action") == "break":
                do = "shake"
            if do in ("disappear", "break") and not (beat["cast"] or len(beat["props"]) > 1):
                do = "shrink" if do == "disappear" else "shake"
            if do == "appear":
                do = "glow" if st.get("visible") else "appear"
            if do == "move":
                return self._event(a, "move", to=self._away(a))
            return self._event(a, do)
        props = [p for p in beat["props"] if p in self.state and not self.state[p].get("holder")]
        prop = tg if tg in props else (props[0] if props else None)
        held = st.get("held")
        if do == "pick_up":
            small = [p for p in props if self.P[p]["cls"] in ("handheld", "small")]
            if small and not held:
                return self._event(a, do, tg if tg in small else small[0])
            do = "use" if prop else "pose"
        if do == "put_down" and not held:
            do = "use" if prop else "pose"
        if do == "throw" and not held:
            small = [p for p in props if self.P[p]["cls"] in ("handheld", "small")]
            if small:
                return self._event(a, "pick_up", tg if tg in small else small[0])
            return self._event(a, "pose", tg, "throw")
        if do == "give":
            other = tg if tg in self.C else next((c for c in beat["cast"] if c != a), None)
            if held and other:
                return self._event(a, do, other)
            return self._event(a, "pose", other or prop, "present")
        if do == "sit_on":
            seat = next((p for p in props if self.P[p]["kind"] in VOCAB["seats"]), None)
            return self._event(a, do, seat) if seat else self._event(a, "pose", None, "sit_floor")
        if do == "ride" and (not prop or self.P[prop]["kind"] not in ("car", "bike", "boat", "plane", "rocket", "train", "bus", "custom")
                             or self.P[prop]["cls"] in ("handheld", "small")):
            do = "move"
        if do == "push" and (not prop or self.P[prop]["cls"] == "large"):
            do = "use" if prop else "pose"
        if do == "push" and self.P[prop]["cls"] in ("handheld", "small"):
            do = "use"
        if do in ("use", "inspect", "push", "ride"):
            if not prop:
                return self._event(a, "pose", None, "inspect" if do == "inspect" else "reach")
            return self._event(a, do, prop, to=self._away(prop) if do in ("push", "ride") else None)
        if do in ("move", "run"):
            return self._event(a, do, None, to=self._away(a))
        if do in ("put_down", "throw"):
            return self._event(a, do, tg if tg != held else None)
        if do == "exit":
            return self._event(a, "exit") if len(beat["cast"]) + len(beat["props"]) > 1 else self._event(a, "move", to=self._away(a))
        if do == "enter":
            return self._event(a, "pose", None, "wave")
        return self._event(a, "pose", tg, self._role_pose(beat, a))

    def _role_pose(self, beat: dict, a: str) -> str:
        options = [p for p in ROLE_POSES.get(beat["role"], ("point", "present")) if p != self.state[a].get("pose")]
        return options[self.vrng.randrange(len(options))]

    def fallback_events(self, beat: dict) -> list[dict]:
        """Act out what the beat says when the choreography left it static."""
        ev = self.change_event(beat)
        if ev:
            return [ev]
        props = list(beat.get("props") or [])
        line = f"{beat.get('intent') or ''}. {beat.get('narration') or ''}"
        items = [x for x in self.story["cast"] + self.story["props"] if x["id"] in beat["cast"] + props]
        order = named(line, items)
        who = next((i for i in order if i in self.C), None) or beat.get("speaker") or (beat["cast"][0] if beat["cast"] else None)
        what = next((i for i in order if i in self.P), None) or (props[0] if props else None)
        char, prop = verbs_in(beat.get("intent") or "")
        if not char:
            char, prop = verbs_in(beat.get("narration") or "")
        out: list[dict] = []
        if who and char:
            if char.startswith("pose:"):
                out.append(self._event(who, "pose", what, char[5:]))
                if what and prop not in ("pulse",):
                    out.append({**self._fit(what, prop, None, beat), "at": 1})
            else:
                out.append(self._fit(who, char, what, beat))
        elif what and prop:
            out.append(self._fit(what, prop, None, beat))
        elif who:
            if what and self.vrng.random() < 0.5:
                options = ROLE_PROPS.get(beat["role"], ("activate", "move"))
                out.append(self._fit(what, options[self.vrng.randrange(len(options))], None, beat))
                out.append({**self._event(who, "pose", what, self._role_pose(beat, who)), "at": 1})
            else:
                out.append(self._event(who, "pose", what, self._role_pose(beat, who)))
        else:
            options = ROLE_PROPS.get(beat["role"], ("activate", "move"))
            out.append(self._fit(what, options[self.vrng.randrange(len(options))], None, beat))
        sig = f"{out[0]['actor']}:{out[0]['do']}:{out[0]['value']}"
        if self.used_fallback and self.used_fallback[-1] == sig:
            a = out[0]["actor"]
            if a in self.C:
                out[0] = self._event(a, "move", to=self._away(a)) if out[0]["do"] != "move" else self._event(a, "pose", what, self._role_pose(beat, a))
                if out[0]["do"] == "pose" and out[0]["value"] == sig.rsplit(":", 1)[1]:
                    out[0]["value"] = "present" if out[0]["value"] != "present" else "look_around"
            else:
                out[0] = self._fit(a, "move" if out[0]["do"] != "move" else "spin", None, beat)
            sig = f"{a}:{out[0]['do']}:{out[0]['value']}"
        self.used_fallback.append(sig)
        return out

    def follow_up(self, beat: dict, events: list[dict]) -> dict | None:
        """A second, smaller action for a shot cut out of a long beat."""
        busy = [e["actor"] for e in events]
        for i in beat["props"] + beat["cast"]:
            if i in self.state and self.state[i].get("visible"):
                if i in self.C:
                    if self.state[i]["pose"] in SEATED:
                        continue
                    return self._event(i, "pose", None, self._role_pose(beat, i))
                if i not in busy or not beat["cast"]:
                    options = ROLE_PROPS.get(beat["role"], ("pulse",))
                    return self._fit(i, options[self.vrng.randrange(len(options))], None, beat)
        if busy and busy[0] in self.P and beat["props"]:
            return self._fit(beat["props"][0], "pulse", None, beat)
        return None

    def vary_actions(self, bi: int, beat: dict, events: list[dict]) -> list[dict]:
        """Break up a beat that repeats the previous beat's actions exactly."""
        if not self.multi:
            return events
        sig = tuple((e["actor"], e["do"], e.get("value"), e.get("target")) for e in events if self.visible(e) and e["do"] != "effect")
        same, self.last_actions = bool(sig) and sig == self.last_actions, sig
        if not same or beat.get("change"):
            return events
        out = list(events)
        for k, e in enumerate(out):
            a = e["actor"]
            if a in self.C and e["do"] == "pose" and e["value"] not in SEATED and self.state.get(a, {}).get("pose") not in SEATED:
                pose = self._role_pose(beat, a)
                if pose == e["value"]:
                    pose = "present" if pose != "present" else "look_around"
                out[k] = {**e, "value": pose}
                self.fixes.append(f"beat {bi}: varied a repeated action")
                return out
            if a in self.P and e["do"] in ("glow", "activate", "grow", "shrink", "fill", "pulse", "shake", "bounce", "wobble", "spin"):
                out[k] = {**self._fit(a, "pulse" if e["do"] != "pulse" else "bounce", None, beat), "at": e["at"]}
                self.fixes.append(f"beat {bi}: varied a repeated action")
                return out
        return events

    def reblock(self, bi: int, beat: dict, ch: dict, events: list[dict]) -> list[dict]:
        """A character who has stood in one spot for a while takes a step to a new mark."""
        if not self.multi or not self.can_reblock():
            return events
        prev = self.story["beats"][bi - 1] if bi else None
        for c in beat["cast"]:
            st = self.state[c]
            moves = any(e["actor"] == c and e["do"] not in ("feel", "face", "label", "effect", "pose") for e in events)
            seated = st["pose"] in SEATED or any(e["actor"] == c and e["do"] == "pose" and e["value"] in SEATED for e in events)
            if not prev or prev["set"] != beat["set"] or c not in prev["cast"] or c in ch["blocking"] or moves or seated:
                self.still_for[c] = 0
                continue
            self.still_for[c] = self.still_for.get(c, 0) + 1
            if self.still_for[c] < 2 or not st["visible"]:
                continue
            self.still_for[c] = 0
            rel = (st["x"] - self.stage_x) / (self.world["halfWidth"] * 0.82)
            mark = "center" if abs(rel) > 0.3 else ("left" if self.vrng.random() < 0.5 else "right")
            if len(beat["cast"]) > 1 and mark != "center":
                other = next(o for o in beat["cast"] if o != c)
                mark = "left" if self.state[other]["x"] > st["x"] else "right"
            self.fixes.append(f"beat {bi}: moved {c} to {mark}")
            mine = [e for e in events if e["actor"] == c and e["do"] == "pose"]
            step = self._event(c, "move", to=mark)
            if mine:
                # Walk over first, then take the pose.
                events = [step, *[{**e, "at": max(e["at"], 1)} if e is mine[0] else e for e in events]]
                events.sort(key=lambda e: e["at"])
            else:
                events = [step, *events]
        return events

    def can_reblock(self) -> bool:
        return True

    def captions(self) -> list[dict]:
        out = []
        max_words = 4 if self.aspect == "9:16" else 6
        if self.story["look"] == "stickman":
            max_words = 2 if self.aspect == "9:16" else 3
        for sh in self.shots:
            ws = [w for w in self.words[sh["beat"]] if sh["start"] - 0.01 <= w["s"] < sh["end"]]
            group: list[dict] = []
            for i, w in enumerate(ws):
                group.append(w)
                nxt = ws[i + 1] if i + 1 < len(ws) else None
                brk = (nxt is None or len(group) >= max_words or re.search(r"[.!?,;:।。、！？]$", w["w"])
                       or nxt["s"] - w["e"] > 0.35 or sum(len(g["w"]) + 1 for g in group) > 26)
                if brk:
                    end = min(sh["end"], nxt["s"] if nxt else w["e"] + 0.4)
                    out.append({"s": group[0]["s"], "e": round(max(end, w["e"] if w["e"] <= sh["end"] else sh["end"]), 3), "words": group})
                    group = []
        for a, b in zip(out, out[1:]):
            a["e"] = min(a["e"], b["s"])
        return out


def check_film(film: dict, problems: list[str], fixes: list[str]) -> dict:
    """Rule checks over the compiled timeline."""
    issues = list(problems)
    shots = film["shots"]
    if not shots or shots[0]["start"] != 0 or abs(shots[-1]["end"] - film["duration"]) > 0.01:
        issues.append("timeline does not cover the full duration")
    for a, b in zip(shots, shots[1:]):
        if abs(a["end"] - b["start"]) > 0.01:
            issues.append(f"gap between shots at {a['end']}")
    event_times = sorted([e["t"] for tr in list(film["actors"].values()) + list(film["objects"].values()) for e in tr["events"]
                          if e["k"] not in ("place", "show", "face")] + [f["t"] for f in film["effects"]] + [s["start"] for s in shots])
    if not any(t < 1.0 for t in event_times if t > 0) and not any(t == 0 for t in event_times[1:]):
        issues.append("no action in the first second")
    gaps = [b - a for a, b in zip(event_times, event_times[1:] + [film["duration"]])]
    if gaps and max(gaps) > 5.0:
        issues.append(f"a {max(gaps):.1f}s stretch has no action or cut")
    for sh in shots:
        if sh["end"] - sh["start"] > 5:
            issues.append(f"shot at {sh['start']}s lasts {sh['end'] - sh['start']:.1f}s")
    # Subjects must be inside the frame at the end of each shot.
    world = film["world"]
    for sh in shots:
        f = sh["focus"]
        if f == "all":
            continue
        tr = film["actors"].get(f) or film["objects"].get(f)
        x = tr["x"]
        holder = None
        for e in tr["events"]:
            if e["t"] >= sh["end"]:
                break
            if e["k"] in ("move", "place") or (e["k"] == "held" and "x" in e):
                x = e["x"]
            if e["k"] == "held":
                holder = e["on"]
        if holder or sh["camera"].get("follow"):
            continue
        c = sh["camera"]["to"]
        sx = film["width"] / 2 + (x - c["x"]) * world["base"] * c["zoom"]
        if not 0.05 * film["width"] <= sx <= 0.95 * film["width"]:
            issues.append(f"focus {f} leaves the frame at {sh['start']}s")
    issues += repeated_pictures(film)
    issues += occlusion_issues(film)
    issues += identity_issues(film)
    issues += technique_issues(film, VOCAB)
    issues += visual_balance_issues(film)
    issues += shot_rhythm_issues(film)
    issues += grounding_issues(film, VOCAB)
    issues += frozen_prop_issues(film)
    return {"issues": issues, "fixes": fixes, "score": max(0, 100 - 8 * len(issues))}


def story_words(story: dict, timestamps: list[dict], duration: float, audio_seconds: float | None = None) -> tuple[list[list[dict]], float]:
    if story.get("story_mode") == "montage":
        from .staging import montage_words
        return montage_words(story, duration), 1.0
    return align_words(story["beats"], timestamps, duration, audio_seconds)


def compile_film(story: dict, choreo: list[dict], timestamps: list[dict], duration: float, aspect: str,
                 seed: int, options: dict, audio_seconds: float | None = None) -> dict:
    words, tempo = story_words(story, timestamps, duration, audio_seconds)
    cls: type[Compiler] = Compiler
    if story.get("composition"):
        from .staging import ComposedCompiler
        cls = ComposedCompiler
    film = cls(story, choreo, words, duration, aspect, seed, options).compile()
    film["sound"]["tempo"] = tempo
    return film
